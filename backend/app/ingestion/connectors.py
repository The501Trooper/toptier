import json
from pathlib import Path

from sqlmodel import Session

from app.ingestion.enrichment import enrich_missing_metadata_batch
from app.ingestion.mappers import map_plex_item, map_steam_item, map_trakt_item
from app.ingestion.upsert import upsert_media_item
from app.models import MediaItem

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _load_fixture(filename: str) -> list[dict]:
    with open(FIXTURES_DIR / filename, encoding="utf-8") as f:
        return json.load(f)


def _run_connector(session: Session, mapper, fixture_filename: str) -> list[MediaItem]:
    items = [upsert_media_item(session, mapper(raw)) for raw in _load_fixture(fixture_filename)]
    enrich_missing_metadata_batch(session, items)
    return items


def run_plex_import(session: Session) -> list[MediaItem]:
    return _run_connector(session, map_plex_item, "plex_sample.json")


def run_steam_import(session: Session) -> list[MediaItem]:
    return _run_connector(session, map_steam_item, "steam_sample.json")


def run_trakt_import(session: Session) -> list[MediaItem]:
    return _run_connector(session, map_trakt_item, "trakt_sample.json")
