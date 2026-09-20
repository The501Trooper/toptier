import json
from pathlib import Path

import httpx
from sqlmodel import Session, select

from app.collection_items import get_or_create_collection_item
from app.ingestion import plex_client
from app.ingestion.enrichment import enrich_missing_metadata_batch
from app.ingestion import steam_client
from app.ingestion.mappers import map_plex_item, map_steam_owned_game, map_trakt_item
from app.ingestion.upsert import upsert_media_item
from app.config import get_settings
from app.models import Collection, MediaItem, PlexConnection, SteamConnection, User

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class PlexNotConnectedError(Exception):
    pass


class SteamNotConnectedError(Exception):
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


def run_steam_import(
    session: Session,
    user: User,
    collection_id: int,
    min_playtime_minutes: int = 0,
    enrich_summaries: bool = False,
) -> list[MediaItem]:
    """Import a Steam account's owned games into a collection.

    Artwork comes from Steam's CDN, derived from each appid, so a 500-game
    library costs exactly one API call. Summary enrichment is off by default
    because it costs one lookup per title — minutes of waiting, and enough
    requests to be rate-limited — while adding nothing the ranking needs.
    """
    connection = session.exec(select(SteamConnection).where(SteamConnection.user_id == user.id)).first()
    if connection is None:
        raise SteamNotConnectedError("No Steam profile connected for this user")

    api_key = connection.api_key or get_settings().steam_api_key
    if not api_key:
        raise SteamNotConnectedError(
            "No Steam API key available. Add one to this connection or set STEAM_API_KEY on the server."
        )

    with httpx.Client() as client:
        raw_games = steam_client.fetch_owned_games(client, api_key, connection.steam_id)

    mapped = [map_steam_owned_game(raw) for raw in raw_games]
    if min_playtime_minutes > 0:
        mapped = [m for m in mapped if m["playtime_minutes"] >= min_playtime_minutes]

    items = [upsert_media_item(session, data) for data in mapped]
    if enrich_summaries:
        enrich_missing_metadata_batch(session, items)
    _add_all_to_collection(session, items, collection_id)
    return items


def run_trakt_import(session: Session, collection_id: int) -> list[MediaItem]:
    return _run_connector(session, map_trakt_item, "trakt_sample.json", collection_id)
