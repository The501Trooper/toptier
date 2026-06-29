import json
from pathlib import Path

import httpx
from sqlmodel import Session, select

from app.collection_items import get_or_create_collection_item
from app.ingestion import plex_client
from app.ingestion.enrichment import enrich_missing_metadata_batch
from app.ingestion.mappers import map_plex_item, map_steam_item, map_trakt_item
from app.ingestion.upsert import upsert_media_item
from app.models import Collection, MediaItem, PlexConnection, User

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class PlexNotConnectedError(Exception):
    pass


def _load_fixture(filename: str) -> list[dict]:
    with open(FIXTURES_DIR / filename, encoding="utf-8") as f:
        return json.load(f)


def _add_all_to_collection(session: Session, items: list[MediaItem], collection_id: int) -> None:
    collection = session.get(Collection, collection_id)
    for item in items:
        if collection is not None and item.media_type == collection.media_type:
            get_or_create_collection_item(session, collection_id, item.id)


def _run_connector(session: Session, mapper, fixture_filename: str, collection_id: int) -> list[MediaItem]:
    items = [upsert_media_item(session, mapper(raw)) for raw in _load_fixture(fixture_filename)]
    enrich_missing_metadata_batch(session, items)
    _add_all_to_collection(session, items, collection_id)
    return items


def run_plex_import(session: Session, user: User, section_keys: list[str], collection_id: int) -> list[MediaItem]:
    connection = session.exec(select(PlexConnection).where(PlexConnection.user_id == user.id)).first()
    if connection is None:
        raise PlexNotConnectedError("No Plex connection saved for this user")

    raw_items = []
    with httpx.Client() as client:
        for section_key in section_keys:
            raw_items.extend(
                plex_client.fetch_section_items(client, connection.server_url, connection.token, section_key)
            )

    items = [upsert_media_item(session, map_plex_item(raw)) for raw in raw_items]
    enrich_missing_metadata_batch(session, items)
    _add_all_to_collection(session, items, collection_id)
    return items


def run_steam_import(session: Session, collection_id: int) -> list[MediaItem]:
    return _run_connector(session, map_steam_item, "steam_sample.json", collection_id)


def run_trakt_import(session: Session, collection_id: int) -> list[MediaItem]:
    return _run_connector(session, map_trakt_item, "trakt_sample.json", collection_id)
