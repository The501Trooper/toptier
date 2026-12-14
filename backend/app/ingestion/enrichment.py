import httpx
from concurrent.futures import ThreadPoolExecutor

from sqlmodel import Session

from app.config import get_settings
from app.ingestion import providers
from app.models import MediaItem

PROVIDER_CHAINS = {
    "movie": [("tmdb_api_key", providers.lookup_tmdb), ("omdb_api_key", providers.lookup_omdb)],
    "tv": [("tmdb_api_key", providers.lookup_tmdb_tv), ("tvdb_api_key", providers.lookup_tvdb)],
    "game": [("steamgriddb_api_key", providers.lookup_steamgriddb), ("rawg_api_key", providers.lookup_rawg)],
    "book": [(None, providers.lookup_openlibrary)],
}

MAX_CONCURRENT_LOOKUPS = 5


def _media_type_str(item: MediaItem) -> str:
    return item.media_type.value if hasattr(item.media_type, "value") else item.media_type


def _gather_metadata(media_type: str, title: str) -> dict:
    settings = get_settings()
    chain = PROVIDER_CHAINS.get(media_type, [])
    found = {"poster_url": None, "summary": None, "year": None}

    with httpx.Client() as client:
        for key_name, lookup_fn in chain:
            if found["poster_url"] and found["summary"] and found["year"]:
                break
            api_key = getattr(settings, key_name) if key_name else None
            if key_name and not api_key:
                continue
            result = lookup_fn(client, api_key, title)
            if result is None:
                continue
            if not found["poster_url"] and result.get("poster_url"):
                found["poster_url"] = result["poster_url"]
            if not found["summary"] and result.get("summary"):
                found["summary"] = result["summary"]
            if not found["year"] and result.get("year"):
                found["year"] = result["year"]

    return found


def _apply_metadata(session: Session, item: MediaItem, found: dict) -> MediaItem:
    if not item.poster_url and found.get("poster_url"):
        item.poster_url = found["poster_url"]
    if not item.summary and found.get("summary"):
        item.summary = found["summary"]
    # A lookup is by title alone, so its year is a guess that a source which
    # knew the exact title (Plex, a search result) must never be overruled by.
    if item.year is None and found.get("year"):
        item.year = found["year"]
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def enrich_missing_metadata(session: Session, item: MediaItem) -> MediaItem:
    if item.poster_url and item.summary:
        return item
    found = _gather_metadata(_media_type_str(item), item.title)
    return _apply_metadata(session, item, found)


def enrich_missing_metadata_batch(session: Session, items: list[MediaItem]) -> list[MediaItem]:
    pending = [item for item in items if not (item.poster_url and item.summary)]
    if not pending:
        return items

    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_LOOKUPS) as executor:
        results = list(
            executor.map(lambda item: _gather_metadata(_media_type_str(item), item.title), pending)
        )

    for item, found in zip(pending, results):
        _apply_metadata(session, item, found)

    return items
