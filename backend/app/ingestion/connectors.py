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
from app.ingestion.watch_status import apply_import_statuses, title_key, unskip_watched
from app.config import get_settings
from app.models import Collection, CollectionItem, MediaItem, MediaType, PlexConnection, SteamConnection, User

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class PlexNotConnectedError(Exception):
    pass


class SteamNotConnectedError(Exception):
    pass


def _load_fixture(filename: str) -> list[dict]:
    with open(FIXTURES_DIR / filename, encoding="utf-8") as f:
        return json.load(f)


def _add_all_to_collection(session: Session, items: list[MediaItem], collection_id: int) -> set[int]:
    """Link items into the collection; return the ids that weren't there before."""
    collection = session.get(Collection, collection_id)
    already = {
        link.media_item_id
        for link in session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection_id)).all()
    }
    added = set()
    for item in items:
        if collection is not None and item.media_type == collection.media_type:
            get_or_create_collection_item(session, collection_id, item.id)
            if item.id not in already:
                added.add(item.id)
    return added


def _run_connector(session: Session, mapper, fixture_filename: str, collection_id: int) -> list[MediaItem]:
    items = [upsert_media_item(session, mapper(raw)) for raw in _load_fixture(fixture_filename)]
    enrich_missing_metadata_batch(session, items)
    _add_all_to_collection(session, items, collection_id)
    return items


def _plex_connection(session: Session, user: User) -> PlexConnection:
    connection = session.exec(select(PlexConnection).where(PlexConnection.user_id == user.id)).first()
    if connection is None:
        raise PlexNotConnectedError("No Plex connection saved for this user")
    return connection


def _fetch_plex_items(connection: PlexConnection, section_keys: list[str] | None) -> list[dict]:
    """Every item in the given sections, or in all movie and show sections."""
    raw_items = []
    with httpx.Client() as client:
        if section_keys is None:
            section_keys = [
                s["key"] for s in plex_client.list_sections(client, connection.server_url, connection.token)
            ]
        for section_key in section_keys:
            raw_items.extend(
                plex_client.fetch_section_items(client, connection.server_url, connection.token, section_key)
            )
    return raw_items


def run_plex_import(
    session: Session,
    user: User,
    section_keys: list[str],
    collection_id: int,
    skip_unwatched: bool = False,
) -> list[MediaItem]:
    connection = _plex_connection(session, user)
    mapped = [map_plex_item(raw) for raw in _fetch_plex_items(connection, section_keys)]

    items = [upsert_media_item(session, data) for data in mapped]
    enrich_missing_metadata_batch(session, items)
    added = _add_all_to_collection(session, items, collection_id)
    apply_import_statuses(
        session, collection_id, [(i, m["watched"]) for i, m in zip(items, mapped)], added, skip_unwatched
    )
    return items


def run_plex_sync(session: Session, user: User) -> list[str]:
    """Un-skip whatever Plex says has been watched, in every movie and TV collection."""
    connection = _plex_connection(session, user)
    watched = {
        title_key(m["title"], m["media_type"], m["year"])
        for m in map(map_plex_item, _fetch_plex_items(connection, None))
        if m["watched"]
    }
    return unskip_watched(session, user.id, {MediaType.movie, MediaType.tv}, watched)


def run_steam_import(
    session: Session,
    user: User,
    collection_id: int,
    min_playtime_minutes: int = 0,
    enrich_summaries: bool = False,
    skip_unplayed: bool = False,
) -> list[MediaItem]:
    """Import a Steam account's owned games into a collection.

    Artwork comes from Steam's CDN, derived from each appid, so a 500-game
    library costs exactly one API call. Summary enrichment is off by default
    because it costs one lookup per title — minutes of waiting, and enough
    requests to be rate-limited — while adding nothing the ranking needs.
    """
    mapped = [map_steam_owned_game(raw) for raw in _fetch_steam_games(session, user)]
    if min_playtime_minutes > 0:
        mapped = [m for m in mapped if m["playtime_minutes"] >= min_playtime_minutes]

    items = [upsert_media_item(session, data) for data in mapped]
    if enrich_summaries:
        enrich_missing_metadata_batch(session, items)
    added = _add_all_to_collection(session, items, collection_id)
    apply_import_statuses(
        session, collection_id, [(i, m["watched"]) for i, m in zip(items, mapped)], added, skip_unplayed
    )
    return items


def _fetch_steam_games(session: Session, user: User) -> list[dict]:
    connection = session.exec(select(SteamConnection).where(SteamConnection.user_id == user.id)).first()
    if connection is None:
        raise SteamNotConnectedError("No Steam profile connected for this user")

    api_key = connection.api_key or get_settings().steam_api_key
    if not api_key:
        raise SteamNotConnectedError(
            "No Steam API key available. Add one to this connection or set STEAM_API_KEY on the server."
        )

    with httpx.Client() as client:
        return steam_client.fetch_owned_games(client, api_key, connection.steam_id)


def run_steam_sync(session: Session, user: User) -> list[str]:
    """Un-skip whatever Steam shows playtime for, in every game collection."""
    watched = {
        title_key(m["title"], m["media_type"], m["year"])
        for m in map(map_steam_owned_game, _fetch_steam_games(session, user))
        if m["watched"]
    }
    return unskip_watched(session, user.id, {MediaType.game}, watched)


def run_trakt_import(session: Session, collection_id: int) -> list[MediaItem]:
    return _run_connector(session, map_trakt_item, "trakt_sample.json", collection_id)
