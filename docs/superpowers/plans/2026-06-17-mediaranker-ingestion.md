# MediaRanker Ingestion Layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the three mock connector endpoints (Plex/Steam/Trakt), the file parser endpoint (JSON/YAML/TXT), and the best-effort metadata enrichment waterfall, on top of the backend built in `2026-06-17-mediaranker-backend-core.md`.

**Architecture:** An `app/ingestion/` package holds connector fixtures + mappers, the file parsers, and the provider waterfall, all as pure/testable functions. A shared `upsert_media_item` helper (keyed on `title` + `media_type` + `source`) is used by every ingestion path so re-running an import doesn't duplicate rows. `enrich_missing_metadata` runs after every ingestion path and only fills `poster_url`/`summary` if they're still null — connector-native data always wins.

**Tech Stack:** Same as backend-core, plus `httpx` for outbound provider calls and `respx` for mocking them in tests (both already in `requirements.txt`).

## Global Constraints

- This plan assumes `2026-06-17-mediaranker-backend-core.md` is fully implemented and its test suite passes.
- Upsert key is always `(title, media_type, source)`.
- Enrichment never overwrites a field the source already populated — only fills nulls.
- Provider waterfall: movie → TMDb → OMDb; tv → TMDb → TVDb; game → SteamGridDB → RAWG; book → Open Library (no key). A provider is skipped if its API key env var isn't set; Open Library needs no key.
- Each provider HTTP call has a 3-second timeout; failures/timeouts are swallowed and treated as "no data," never raised to the caller.
- File parser partial-success contract: `{"imported": [<ids>], "errors": [{"line": int, "reason": str}]}`.

---

## File Structure

```
backend/
  app/
    config.py                          # MODIFY: add provider API key settings
    main.py                            # MODIFY: include ingest router
    ingestion/
      __init__.py
      upsert.py                        # upsert_media_item
      providers.py                     # lookup_tmdb, lookup_omdb, lookup_tvdb, lookup_rawg, lookup_steamgriddb, lookup_openlibrary
      enrichment.py                    # enrich_missing_metadata
      mappers.py                       # map_plex_item, map_steam_item, map_trakt_item
      connectors.py                    # run_plex_import, run_steam_import, run_trakt_import
      file_parser.py                   # parse_json_list, parse_yaml_list, parse_txt_list
      fixtures/
        plex_sample.json
        steam_sample.json
        trakt_sample.json
    routers/
      ingest.py                        # POST /api/ingest/{plex,steam,trakt,file}
  tests/
    test_upsert.py
    test_providers.py
    test_enrichment.py
    test_mappers.py
    test_connectors.py
    test_file_parser.py
    test_ingest_file_endpoint.py
    test_ingestion_integration.py
```

---

### Task 1: Upsert helper

**Files:**
- Create: `backend/app/ingestion/__init__.py` (empty)
- Create: `backend/app/ingestion/upsert.py`
- Test: `backend/tests/test_upsert.py`

**Interfaces:**
- Consumes: `app.models.MediaItem` (from backend-core Task 2).
- Produces: `upsert_media_item(session, data: dict) -> MediaItem` — used by Tasks 4 and 6. `data` keys: `title`, `media_type`, `source`, and optionally `summary`, `poster_url`, `tags`, `external_ids`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_upsert.py
from app.ingestion.upsert import upsert_media_item


def test_upsert_creates_new_item(session):
    item = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "manual",
        "summary": "A desert planet.", "poster_url": "http://x/dune.jpg", "tags": ["scifi"],
    })
    assert item.id is not None
    assert item.summary == "A desert planet."


def test_upsert_updates_existing_item_on_matching_key(session):
    first = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "plex", "summary": None, "poster_url": None,
    })
    second = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "plex",
        "summary": "Now with a summary.", "poster_url": "http://x/dune.jpg",
    })
    assert second.id == first.id
    assert second.summary == "Now with a summary."


def test_upsert_does_not_blank_out_existing_fields(session):
    first = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "plex",
        "summary": "Original summary.", "poster_url": "http://x/dune.jpg",
    })
    second = upsert_media_item(session, {
        "title": "Dune", "media_type": "movie", "source": "plex", "summary": None, "poster_url": None,
    })
    assert second.id == first.id
    assert second.summary == "Original summary."
    assert second.poster_url == "http://x/dune.jpg"


def test_upsert_distinguishes_by_source(session):
    plex_item = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "plex"})
    manual_item = upsert_media_item(session, {"title": "Dune", "media_type": "movie", "source": "manual"})
    assert plex_item.id != manual_item.id
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_upsert.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.ingestion'`

- [ ] **Step 3: Write `app/ingestion/upsert.py`**

```python
from sqlmodel import Session, select

from app.models import MediaItem


def upsert_media_item(session: Session, data: dict) -> MediaItem:
    existing = session.exec(
        select(MediaItem).where(
            MediaItem.title == data["title"],
            MediaItem.media_type == data["media_type"],
            MediaItem.source == data["source"],
        )
    ).first()

    if existing:
        existing.summary = data.get("summary") or existing.summary
        existing.poster_url = data.get("poster_url") or existing.poster_url
        existing.tags = data.get("tags") or existing.tags
        existing.external_ids = data.get("external_ids") or existing.external_ids
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing

    item = MediaItem(
        title=data["title"],
        media_type=data["media_type"],
        source=data["source"],
        summary=data.get("summary"),
        poster_url=data.get("poster_url"),
        tags=data.get("tags") or [],
        external_ids=data.get("external_ids"),
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return item
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_upsert.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/ingestion/__init__.py backend/app/ingestion/upsert.py backend/tests/test_upsert.py
git commit -m "feat: add upsert helper for ingested media items"
```

---

### Task 2: Provider API keys + metadata enrichment waterfall

**Files:**
- Modify: `backend/app/config.py` (add provider API key fields)
- Create: `backend/app/ingestion/providers.py`
- Create: `backend/app/ingestion/enrichment.py`
- Test: `backend/tests/test_providers.py`
- Test: `backend/tests/test_enrichment.py`

**Interfaces:**
- Consumes: `app.models.MediaItem` (backend-core Task 2), `app.config.get_settings` (backend-core Task 1, modified here).
- Produces: `lookup_tmdb/omdb/tvdb/rawg/steamgriddb/openlibrary(client, api_key, title) -> dict | None`. `enrich_missing_metadata(session, item) -> MediaItem` — used by Tasks 4 and 6.

- [ ] **Step 1: Write the failing tests**

```python
# backend/tests/test_providers.py
import respx
from httpx import Client, Response

from app.ingestion.providers import (
    lookup_omdb,
    lookup_openlibrary,
    lookup_rawg,
    lookup_tmdb,
)


@respx.mock
def test_lookup_tmdb_returns_poster_and_summary():
    respx.get("https://api.themoviedb.org/3/search/movie").mock(
        return_value=Response(200, json={"results": [{"poster_path": "/abc.jpg", "overview": "A movie."}]})
    )
    with Client() as client:
        result = lookup_tmdb(client, "fake-key", "Inception")
    assert result == {"poster_url": "https://image.tmdb.org/t/p/w500/abc.jpg", "summary": "A movie."}


@respx.mock
def test_lookup_tmdb_returns_none_when_no_results():
    respx.get("https://api.themoviedb.org/3/search/movie").mock(return_value=Response(200, json={"results": []}))
    with Client() as client:
        result = lookup_tmdb(client, "fake-key", "Nonexistent Movie")
    assert result is None


@respx.mock
def test_lookup_omdb_handles_not_found_response():
    respx.get("https://www.omdbapi.com/").mock(return_value=Response(200, json={"Response": "False"}))
    with Client() as client:
        result = lookup_omdb(client, "fake-key", "Nonexistent Movie")
    assert result is None


@respx.mock
def test_lookup_rawg_returns_poster_and_summary():
    respx.get("https://api.rawg.io/api/games").mock(
        return_value=Response(
            200, json={"results": [{"background_image": "http://x/game.jpg", "description_raw": "A game."}]}
        )
    )
    with Client() as client:
        result = lookup_rawg(client, "fake-key", "Portal 2")
    assert result == {"poster_url": "http://x/game.jpg", "summary": "A game."}


@respx.mock
def test_lookup_openlibrary_returns_poster_only():
    respx.get("https://openlibrary.org/search.json").mock(return_value=Response(200, json={"docs": [{"cover_i": 12345}]}))
    with Client() as client:
        result = lookup_openlibrary(client, None, "Dune")
    assert result == {"poster_url": "https://covers.openlibrary.org/b/id/12345-L.jpg", "summary": None}


@respx.mock
def test_lookup_handles_http_error_gracefully():
    respx.get("https://api.themoviedb.org/3/search/movie").mock(return_value=Response(500))
    with Client() as client:
        result = lookup_tmdb(client, "fake-key", "Inception")
    assert result is None
```

```python
# backend/tests/test_enrichment.py
import respx
from httpx import Response

from app.config import get_settings
from app.ingestion.enrichment import enrich_missing_metadata
from app.models import MediaItem, MediaSource, MediaType


@respx.mock
def test_enrich_fills_missing_poster_but_not_existing_summary(session, monkeypatch):
    monkeypatch.setenv("TMDB_API_KEY", "fake-key")
    get_settings.cache_clear()
    respx.get("https://api.themoviedb.org/3/search/movie").mock(
        return_value=Response(200, json={"results": [{"poster_path": "/abc.jpg", "overview": "From TMDb."}]})
    )

    item = MediaItem(title="Inception", media_type=MediaType.movie, source=MediaSource.manual, summary="Existing summary")
    session.add(item)
    session.commit()
    session.refresh(item)

    enrich_missing_metadata(session, item)

    assert item.poster_url == "https://image.tmdb.org/t/p/w500/abc.jpg"
    assert item.summary == "Existing summary"
    get_settings.cache_clear()


@respx.mock
def test_enrich_skips_provider_without_api_key(session, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    monkeypatch.delenv("OMDB_API_KEY", raising=False)
    get_settings.cache_clear()

    item = MediaItem(title="Unknown Movie", media_type=MediaType.movie, source=MediaSource.manual)
    session.add(item)
    session.commit()
    session.refresh(item)

    enrich_missing_metadata(session, item)

    assert item.poster_url is None
    assert item.summary is None
    get_settings.cache_clear()


@respx.mock
def test_enrich_book_uses_open_library_without_key(session):
    respx.get("https://openlibrary.org/search.json").mock(return_value=Response(200, json={"docs": [{"cover_i": 999}]}))

    item = MediaItem(title="Dune", media_type=MediaType.book, source=MediaSource.manual)
    session.add(item)
    session.commit()
    session.refresh(item)

    enrich_missing_metadata(session, item)

    assert item.poster_url == "https://covers.openlibrary.org/b/id/999-L.jpg"


def test_enrich_skips_entirely_when_both_fields_already_present(session):
    item = MediaItem(
        title="Dune", media_type=MediaType.movie, source=MediaSource.manual,
        poster_url="http://existing/poster.jpg", summary="Existing.",
    )
    session.add(item)
    session.commit()
    session.refresh(item)

    enrich_missing_metadata(session, item)

    assert item.poster_url == "http://existing/poster.jpg"
    assert item.summary == "Existing."
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && pytest tests/test_providers.py tests/test_enrichment.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.ingestion.providers'`

- [ ] **Step 3: Add provider API keys to `app/config.py`**

Add these fields to the `Settings` class (alongside the existing `cors_origins` field):

```python
    tmdb_api_key: str | None = None
    omdb_api_key: str | None = None
    tvdb_api_key: str | None = None
    rawg_api_key: str | None = None
    steamgriddb_api_key: str | None = None
```

- [ ] **Step 4: Write `app/ingestion/providers.py`**

```python
import httpx


def _safe_get(client: httpx.Client, url: str, params: dict, headers: dict | None = None) -> dict | None:
    try:
        resp = client.get(url, params=params, headers=headers, timeout=3.0)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError:
        return None


def lookup_tmdb(client: httpx.Client, api_key: str, title: str) -> dict | None:
    data = _safe_get(client, "https://api.themoviedb.org/3/search/movie", {"api_key": api_key, "query": title})
    if not data or not data.get("results"):
        return None
    result = data["results"][0]
    poster_path = result.get("poster_path")
    return {
        "poster_url": f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else None,
        "summary": result.get("overview"),
    }


def lookup_omdb(client: httpx.Client, api_key: str, title: str) -> dict | None:
    data = _safe_get(client, "https://www.omdbapi.com/", {"apikey": api_key, "t": title})
    if not data or data.get("Response") == "False":
        return None
    return {
        "poster_url": data.get("Poster") if data.get("Poster") not in (None, "N/A") else None,
        "summary": data.get("Plot") if data.get("Plot") not in (None, "N/A") else None,
    }


def lookup_tvdb(client: httpx.Client, api_key: str, title: str) -> dict | None:
    data = _safe_get(client, "https://api4.thetvdb.com/v4/search", {"query": title, "type": "series"})
    if not data or not data.get("data"):
        return None
    result = data["data"][0]
    return {"poster_url": result.get("image_url"), "summary": result.get("overview")}


def lookup_rawg(client: httpx.Client, api_key: str, title: str) -> dict | None:
    data = _safe_get(client, "https://api.rawg.io/api/games", {"key": api_key, "search": title})
    if not data or not data.get("results"):
        return None
    result = data["results"][0]
    return {"poster_url": result.get("background_image"), "summary": result.get("description_raw")}


def lookup_steamgriddb(client: httpx.Client, api_key: str, title: str) -> dict | None:
    headers = {"Authorization": f"Bearer {api_key}"}
    search = _safe_get(client, f"https://www.steamgriddb.com/api/v2/search/autocomplete/{title}", {}, headers)
    if not search or not search.get("data"):
        return None
    game_id = search["data"][0]["id"]
    grids = _safe_get(client, f"https://www.steamgriddb.com/api/v2/grids/game/{game_id}", {}, headers)
    if not grids or not grids.get("data"):
        return {"poster_url": None, "summary": None}
    return {"poster_url": grids["data"][0].get("url"), "summary": None}


def lookup_openlibrary(client: httpx.Client, api_key: str | None, title: str) -> dict | None:
    data = _safe_get(client, "https://openlibrary.org/search.json", {"title": title, "limit": 1})
    if not data or not data.get("docs"):
        return None
    cover_id = data["docs"][0].get("cover_i")
    return {
        "poster_url": f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg" if cover_id else None,
        "summary": None,
    }
```

- [ ] **Step 5: Write `app/ingestion/enrichment.py`**

HTTP lookups (`_gather_metadata`) are pure and hold no DB state, so a batch
of them can run concurrently in a thread pool. Applying results to a
`MediaItem` and committing (`_apply_metadata`) touches the SQLAlchemy
`Session`, which is **not** thread-safe, so that part always runs
sequentially in the calling thread, after all lookups have finished.

```python
import httpx
from concurrent.futures import ThreadPoolExecutor

from sqlmodel import Session

from app.config import get_settings
from app.ingestion import providers
from app.models import MediaItem

PROVIDER_CHAINS = {
    "movie": [("tmdb_api_key", providers.lookup_tmdb), ("omdb_api_key", providers.lookup_omdb)],
    "tv": [("tmdb_api_key", providers.lookup_tmdb), ("tvdb_api_key", providers.lookup_tvdb)],
    "game": [("steamgriddb_api_key", providers.lookup_steamgriddb), ("rawg_api_key", providers.lookup_rawg)],
    "book": [(None, providers.lookup_openlibrary)],
}

MAX_CONCURRENT_LOOKUPS = 5


def _media_type_str(item: MediaItem) -> str:
    return item.media_type.value if hasattr(item.media_type, "value") else item.media_type


def _gather_metadata(media_type: str, title: str) -> dict:
    settings = get_settings()
    chain = PROVIDER_CHAINS.get(media_type, [])
    found = {"poster_url": None, "summary": None}

    with httpx.Client() as client:
        for key_name, lookup_fn in chain:
            if found["poster_url"] and found["summary"]:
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

    return found


def _apply_metadata(session: Session, item: MediaItem, found: dict) -> MediaItem:
    if not item.poster_url and found.get("poster_url"):
        item.poster_url = found["poster_url"]
    if not item.summary and found.get("summary"):
        item.summary = found["summary"]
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
```

- [ ] **Step 6: Add a batch-enrichment test to `tests/test_enrichment.py`**

```python
def test_enrich_batch_only_looks_up_items_missing_metadata(session):
    complete = MediaItem(
        title="Already Done", media_type=MediaType.book, source=MediaSource.manual,
        poster_url="http://existing/poster.jpg", summary="Existing.",
    )
    incomplete = MediaItem(title="Dune", media_type=MediaType.book, source=MediaSource.manual)
    session.add(complete)
    session.add(incomplete)
    session.commit()
    session.refresh(complete)
    session.refresh(incomplete)

    from app.ingestion.enrichment import enrich_missing_metadata_batch

    with respx.mock:
        route = respx.get("https://openlibrary.org/search.json").mock(
            return_value=Response(200, json={"docs": [{"cover_i": 555}]})
        )
        enrich_missing_metadata_batch(session, [complete, incomplete])
        assert route.call_count == 1

    assert incomplete.poster_url == "https://covers.openlibrary.org/b/id/555-L.jpg"
    assert complete.poster_url == "http://existing/poster.jpg"
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd backend && pytest tests/test_providers.py tests/test_enrichment.py -v`
Expected: PASS (11 tests)

- [ ] **Step 8: Commit**

```bash
git add backend/app/config.py backend/app/ingestion/providers.py backend/app/ingestion/enrichment.py backend/tests/test_providers.py backend/tests/test_enrichment.py
git commit -m "feat: add metadata provider waterfall and gap-filling enrichment"
```

---

### Task 3: Connector fixtures + mappers (Plex/Steam/Trakt)

**Files:**
- Create: `backend/app/ingestion/fixtures/plex_sample.json`
- Create: `backend/app/ingestion/fixtures/steam_sample.json`
- Create: `backend/app/ingestion/fixtures/trakt_sample.json`
- Create: `backend/app/ingestion/mappers.py`
- Test: `backend/tests/test_mappers.py`

**Interfaces:**
- Produces: `map_plex_item(raw: dict) -> dict`, `map_steam_item(raw: dict) -> dict`, `map_trakt_item(raw: dict) -> dict`. Each returns a dict with keys `title`, `media_type`, `summary`, `poster_url`, `tags`, `source`, `external_ids` — the shape `upsert_media_item` (Task 1) expects. Used by Task 4.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_mappers.py
from app.ingestion.mappers import map_plex_item, map_steam_item, map_trakt_item


def test_map_plex_item_movie():
    raw = {
        "title": "Inception", "type": "movie", "summary": "A heist within a dream.",
        "thumb": "http://plex/inception.jpg", "Genre": [{"tag": "Sci-Fi"}, {"tag": "Thriller"}],
    }
    result = map_plex_item(raw)
    assert result == {
        "title": "Inception", "media_type": "movie", "summary": "A heist within a dream.",
        "poster_url": "http://plex/inception.jpg", "tags": ["Sci-Fi", "Thriller"],
        "source": "plex", "external_ids": None,
    }


def test_map_plex_item_show_becomes_tv():
    result = map_plex_item({"title": "Breaking Bad", "type": "show", "Genre": []})
    assert result["media_type"] == "tv"


def test_map_steam_item():
    raw = {
        "appid": 620, "name": "Portal 2", "short_description": "A puzzle game.",
        "header_image": "http://steam/620.jpg", "genres": [{"description": "Puzzle"}],
    }
    result = map_steam_item(raw)
    assert result == {
        "title": "Portal 2", "media_type": "game", "summary": "A puzzle game.",
        "poster_url": "http://steam/620.jpg", "tags": ["Puzzle"],
        "source": "steam", "external_ids": {"steam_appid": 620},
    }


def test_map_trakt_item_movie():
    raw = {
        "movie": {
            "title": "The Matrix", "overview": "A hacker learns the truth.",
            "genres": ["action", "sci-fi"], "images": {"poster": {"full": "http://trakt/matrix.jpg"}},
        }
    }
    result = map_trakt_item(raw)
    assert result == {
        "title": "The Matrix", "media_type": "movie", "summary": "A hacker learns the truth.",
        "poster_url": "http://trakt/matrix.jpg", "tags": ["action", "sci-fi"],
        "source": "trakt", "external_ids": None,
    }


def test_map_trakt_item_show():
    raw = {"show": {"title": "The Wire", "overview": "Baltimore crime.", "genres": ["drama"]}}
    result = map_trakt_item(raw)
    assert result["media_type"] == "tv"
    assert result["poster_url"] is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_mappers.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.ingestion.mappers'`

- [ ] **Step 3: Write the fixture files**

```json
// backend/app/ingestion/fixtures/plex_sample.json
[
  {
    "title": "Inception",
    "type": "movie",
    "summary": "A thief who steals corporate secrets through dream-sharing is given a final task.",
    "thumb": "https://plex.example/library/metadata/1/thumb",
    "Genre": [{"tag": "Sci-Fi"}, {"tag": "Thriller"}]
  },
  {
    "title": "Breaking Bad",
    "type": "show",
    "summary": "A chemistry teacher turns to manufacturing drugs.",
    "thumb": "https://plex.example/library/metadata/2/thumb",
    "Genre": [{"tag": "Crime"}, {"tag": "Drama"}]
  }
]
```

```json
// backend/app/ingestion/fixtures/steam_sample.json
[
  {
    "appid": 620,
    "name": "Portal 2",
    "short_description": "The hilarious physics-based puzzle game.",
    "header_image": "https://steam.example/620/header.jpg",
    "genres": [{"description": "Puzzle"}, {"description": "Sci-Fi"}]
  },
  {
    "appid": 1091500,
    "name": "Cyberpunk 2077",
    "short_description": "An open-world action RPG.",
    "header_image": "https://steam.example/1091500/header.jpg",
    "genres": [{"description": "RPG"}, {"description": "Action"}]
  }
]
```

```json
// backend/app/ingestion/fixtures/trakt_sample.json
[
  {
    "movie": {
      "title": "The Matrix",
      "overview": "A computer hacker learns about the true nature of reality.",
      "genres": ["action", "sci-fi"],
      "images": {"poster": {"full": "https://trakt.example/matrix/poster.jpg"}}
    }
  },
  {
    "show": {
      "title": "The Wire",
      "overview": "Baltimore's drug scene as seen through dealers and police.",
      "genres": ["crime", "drama"],
      "images": {"poster": {"full": "https://trakt.example/wire/poster.jpg"}}
    }
  }
]
```

- [ ] **Step 4: Write `app/ingestion/mappers.py`**

```python
def map_plex_item(raw: dict) -> dict:
    return {
        "title": raw["title"],
        "media_type": "movie" if raw.get("type") == "movie" else "tv",
        "summary": raw.get("summary"),
        "poster_url": raw.get("thumb"),
        "tags": [g["tag"] for g in raw.get("Genre", [])],
        "source": "plex",
        "external_ids": None,
    }


def map_steam_item(raw: dict) -> dict:
    return {
        "title": raw["name"],
        "media_type": "game",
        "summary": raw.get("short_description"),
        "poster_url": raw.get("header_image"),
        "tags": [g["description"] for g in raw.get("genres", [])],
        "source": "steam",
        "external_ids": {"steam_appid": raw["appid"]},
    }


def map_trakt_item(raw: dict) -> dict:
    is_movie = "movie" in raw
    inner = raw["movie"] if is_movie else raw["show"]
    poster = (inner.get("images") or {}).get("poster", {}).get("full")
    return {
        "title": inner["title"],
        "media_type": "movie" if is_movie else "tv",
        "summary": inner.get("overview"),
        "poster_url": poster,
        "tags": inner.get("genres", []),
        "source": "trakt",
        "external_ids": None,
    }
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && pytest tests/test_mappers.py -v`
Expected: PASS (5 tests)

- [ ] **Step 6: Commit**

```bash
git add backend/app/ingestion/fixtures backend/app/ingestion/mappers.py backend/tests/test_mappers.py
git commit -m "feat: add Plex/Steam/Trakt fixtures and mapper functions"
```

---

### Task 4: Connector runner + mock connector endpoints

**Files:**
- Create: `backend/app/ingestion/connectors.py`
- Create: `backend/app/routers/ingest.py`
- Modify: `backend/app/main.py` (include ingest router)
- Test: `backend/tests/test_connectors.py`

**Interfaces:**
- Consumes: `app.ingestion.mappers.{map_plex_item, map_steam_item, map_trakt_item}` (Task 3), `app.ingestion.upsert.upsert_media_item` (Task 1), `app.ingestion.enrichment.enrich_missing_metadata_batch` (Task 2).
- Produces: `run_plex_import(session) -> list[MediaItem]`, `run_steam_import(session) -> list[MediaItem]`, `run_trakt_import(session) -> list[MediaItem]`. Routes `POST /api/ingest/plex`, `POST /api/ingest/steam`, `POST /api/ingest/trakt`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_connectors.py
from app.ingestion.connectors import run_plex_import, run_steam_import, run_trakt_import


def test_run_plex_import_creates_items_from_fixture(session):
    items = run_plex_import(session)
    titles = {i.title for i in items}
    assert "Inception" in titles
    assert "Breaking Bad" in titles
    assert all(i.source == "plex" for i in items)


def test_run_plex_import_is_idempotent(session):
    first = run_plex_import(session)
    second = run_plex_import(session)
    assert {i.id for i in first} == {i.id for i in second}


def test_run_steam_import_creates_game_items(session):
    items = run_steam_import(session)
    assert all(i.media_type == "game" for i in items)
    assert any(i.external_ids and i.external_ids.get("steam_appid") == 620 for i in items)


def test_run_trakt_import_creates_movie_and_tv_items(session):
    items = run_trakt_import(session)
    media_types = {i.media_type for i in items}
    assert media_types == {"movie", "tv"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_connectors.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.ingestion.connectors'`

- [ ] **Step 3: Write `app/ingestion/connectors.py`**

```python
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
```

- [ ] **Step 4: Write `app/routers/ingest.py`**

```python
from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.ingestion.connectors import run_plex_import, run_steam_import, run_trakt_import
from app.models import User
from app.schemas import MediaItemRead
from app.security import get_current_user

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.post("/plex", response_model=list[MediaItemRead])
def ingest_plex(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return run_plex_import(session)


@router.post("/steam", response_model=list[MediaItemRead])
def ingest_steam(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return run_steam_import(session)


@router.post("/trakt", response_model=list[MediaItemRead])
def ingest_trakt(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return run_trakt_import(session)
```

- [ ] **Step 5: Wire the router into `app/main.py`**

Add to the imports: `from app.routers import auth, export, ingest, leaderboard, matchup, media`
Add: `app.include_router(ingest.router)`

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && pytest tests/test_connectors.py -v`
Expected: PASS (4 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/ingestion/connectors.py backend/app/routers/ingest.py backend/app/main.py backend/tests/test_connectors.py
git commit -m "feat: add mock connector endpoints for Plex/Steam/Trakt"
```

---

### Task 5: File parsers (JSON/YAML/TXT)

**Files:**
- Create: `backend/app/ingestion/file_parser.py`
- Test: `backend/tests/test_file_parser.py`

**Interfaces:**
- Produces: `parse_json_list(raw: bytes) -> tuple[list[dict], list[dict]]`, `parse_yaml_list(raw: bytes) -> tuple[list[dict], list[dict]]`, `parse_txt_list(raw: bytes, default_media_type: str | None) -> tuple[list[dict], list[dict]]`. Each valid row dict has keys `title`, `media_type`, `tags`. Each error dict has keys `line`, `reason`. Used by Task 6.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_file_parser.py
from app.ingestion.file_parser import parse_json_list, parse_txt_list, parse_yaml_list


def test_parse_json_list_valid():
    raw = b'[{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]'
    rows, errors = parse_json_list(raw)
    assert rows == [{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]
    assert errors == []


def test_parse_json_list_reports_invalid_json():
    rows, errors = parse_json_list(b"not json")
    assert rows == []
    assert len(errors) == 1


def test_parse_json_list_reports_missing_required_field():
    rows, errors = parse_json_list(b'[{"title": "Dune"}]')
    assert rows == []
    assert errors[0]["line"] == 1


def test_parse_yaml_list_valid():
    raw = b"- title: Dune\n  media_type: book\n  tags: [scifi]\n"
    rows, errors = parse_yaml_list(raw)
    assert rows == [{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]
    assert errors == []


def test_parse_txt_list_full_line():
    rows, errors = parse_txt_list(b"Dune :: book :: scifi,classic", default_media_type=None)
    assert rows == [{"title": "Dune", "media_type": "book", "tags": ["scifi", "classic"]}]
    assert errors == []


def test_parse_txt_list_uses_default_media_type():
    rows, errors = parse_txt_list(b"Dune", default_media_type="book")
    assert rows == [{"title": "Dune", "media_type": "book", "tags": []}]


def test_parse_txt_list_errors_without_media_type_or_default():
    rows, errors = parse_txt_list(b"Dune", default_media_type=None)
    assert rows == []
    assert errors[0]["line"] == 1


def test_parse_txt_list_skips_blank_lines():
    rows, errors = parse_txt_list(b"Dune :: book\n\nFoundation :: book", default_media_type=None)
    assert [r["title"] for r in rows] == ["Dune", "Foundation"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_file_parser.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.ingestion.file_parser'`

- [ ] **Step 3: Write `app/ingestion/file_parser.py`**

```python
import json

import yaml


def _validate_rows(rows: list) -> tuple[list[dict], list[dict]]:
    valid = []
    errors = []
    for idx, row in enumerate(rows, start=1):
        if not isinstance(row, dict) or "title" not in row or "media_type" not in row:
            errors.append({"line": idx, "reason": "Row must be an object with 'title' and 'media_type'"})
            continue
        valid.append({
            "title": row["title"],
            "media_type": row["media_type"],
            "tags": row.get("tags", []),
        })
    return valid, errors


def parse_json_list(raw: bytes) -> tuple[list[dict], list[dict]]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return [], [{"line": 0, "reason": f"Invalid JSON: {exc}"}]

    if not isinstance(data, list):
        return [], [{"line": 0, "reason": "Top-level JSON must be a list"}]

    return _validate_rows(data)


def parse_yaml_list(raw: bytes) -> tuple[list[dict], list[dict]]:
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return [], [{"line": 0, "reason": f"Invalid YAML: {exc}"}]

    if not isinstance(data, list):
        return [], [{"line": 0, "reason": "Top-level YAML must be a list"}]

    return _validate_rows(data)


def parse_txt_list(raw: bytes, default_media_type: str | None) -> tuple[list[dict], list[dict]]:
    valid = []
    errors = []
    text = raw.decode("utf-8")
    for idx, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split("::")]
        title = parts[0]
        media_type = parts[1] if len(parts) > 1 and parts[1] else default_media_type
        tags = [t.strip() for t in parts[2].split(",")] if len(parts) > 2 and parts[2] else []
        if not media_type:
            errors.append({"line": idx, "reason": "No media_type given and no default_media_type provided"})
            continue
        valid.append({"title": title, "media_type": media_type, "tags": tags})
    return valid, errors
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_file_parser.py -v`
Expected: PASS (8 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/ingestion/file_parser.py backend/tests/test_file_parser.py
git commit -m "feat: add JSON/YAML/TXT file parsers for media import"
```

---

### Task 6: File import endpoint

**Files:**
- Modify: `backend/app/routers/ingest.py` (add `POST /api/ingest/file`)
- Test: `backend/tests/test_ingest_file_endpoint.py`

**Interfaces:**
- Consumes: `app.ingestion.file_parser.{parse_json_list, parse_yaml_list, parse_txt_list}` (Task 5), `app.ingestion.upsert.upsert_media_item` (Task 1), `app.ingestion.enrichment.enrich_missing_metadata_batch` (Task 2).
- Produces: Route `POST /api/ingest/file` returning `{"imported": [<ids>], "errors": [{"line", "reason"}]}`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_ingest_file_endpoint.py
def test_ingest_json_file(auth_client):
    payload = b'[{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]'
    resp = auth_client.post(
        "/api/ingest/file", files={"file": ("list.json", payload, "application/json")}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["imported"]) == 1
    assert body["errors"] == []


def test_ingest_txt_file_with_default_media_type(auth_client):
    payload = b"Dune\nFoundation"
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.txt", payload, "text/plain")},
        data={"default_media_type": "book"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["imported"]) == 2


def test_ingest_file_partial_success_reports_errors(auth_client):
    payload = b'[{"title": "Dune", "media_type": "book"}, {"title": "Missing Type"}]'
    resp = auth_client.post(
        "/api/ingest/file", files={"file": ("list.json", payload, "application/json")}
    )
    body = resp.json()
    assert len(body["imported"]) == 1
    assert len(body["errors"]) == 1
    assert body["errors"][0]["line"] == 2


def test_ingest_file_rejects_unsupported_extension(auth_client):
    resp = auth_client.post(
        "/api/ingest/file", files={"file": ("list.csv", b"a,b,c", "text/csv")}
    )
    assert resp.status_code == 400
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_ingest_file_endpoint.py -v`
Expected: FAIL with 404 (route doesn't exist yet)

- [ ] **Step 3: Add the file endpoint to `app/routers/ingest.py`**

Add to the imports:
```python
from fastapi import Form, HTTPException, UploadFile

from app.ingestion.enrichment import enrich_missing_metadata_batch
from app.ingestion.file_parser import parse_json_list, parse_txt_list, parse_yaml_list
from app.ingestion.upsert import upsert_media_item
from app.models import MediaSource
```

Add the route:
```python
@router.post("/file")
async def ingest_file(
    file: UploadFile,
    default_media_type: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    raw = await file.read()
    filename = (file.filename or "").lower()

    if filename.endswith(".json"):
        rows, errors = parse_json_list(raw)
    elif filename.endswith(".yaml") or filename.endswith(".yml"):
        rows, errors = parse_yaml_list(raw)
    elif filename.endswith(".txt"):
        rows, errors = parse_txt_list(raw, default_media_type)
    else:
        raise HTTPException(status_code=400, detail="Unsupported file type. Use .json, .yaml, or .txt")

    items = [
        upsert_media_item(session, {
            "title": row["title"], "media_type": row["media_type"], "tags": row["tags"],
            "source": MediaSource.file_import, "summary": None, "poster_url": None, "external_ids": None,
        })
        for row in rows
    ]
    enrich_missing_metadata_batch(session, items)

    return {"imported": [item.id for item in items], "errors": errors}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_ingest_file_endpoint.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/routers/ingest.py backend/tests/test_ingest_file_endpoint.py
git commit -m "feat: add file import endpoint for JSON/YAML/TXT lists"
```

---

### Task 7: Full ingestion integration test

**Files:**
- Test: `backend/tests/test_ingestion_integration.py`

**Interfaces:**
- Consumes: every ingestion route from Tasks 4 and 6. No new production code — this task only adds a capstone test confirming connectors, file import, and enrichment work together.

- [ ] **Step 1: Write the test**

```python
# backend/tests/test_ingestion_integration.py
import respx
from httpx import Response


def test_connectors_and_file_import_populate_catalog(auth_client):
    plex_resp = auth_client.post("/api/ingest/plex")
    assert plex_resp.status_code == 200
    assert len(plex_resp.json()) == 2

    steam_resp = auth_client.post("/api/ingest/steam")
    assert steam_resp.status_code == 200

    trakt_resp = auth_client.post("/api/ingest/trakt")
    assert trakt_resp.status_code == 200

    file_resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.json", b'[{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]', "application/json")},
    )
    assert file_resp.status_code == 200
    assert len(file_resp.json()["imported"]) == 1

    catalog = auth_client.get("/api/media").json()
    titles = {i["title"] for i in catalog}
    assert {"Inception", "Breaking Bad", "Portal 2", "Cyberpunk 2077", "The Matrix", "The Wire", "Dune"} <= titles


@respx.mock
def test_connector_data_is_not_overwritten_by_enrichment(auth_client, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("TMDB_API_KEY", "fake-key")
    get_settings.cache_clear()
    respx.get("https://api.themoviedb.org/3/search/movie").mock(
        return_value=Response(200, json={"results": [{"poster_path": "/wrong.jpg", "overview": "Wrong overview."}]})
    )

    resp = auth_client.post("/api/ingest/plex")
    items = resp.json()
    inception = next(i for i in items if i["title"] == "Inception")

    # Plex fixture already supplies a poster_url and summary, so the TMDb
    # mock above must never be consulted for this item.
    assert inception["poster_url"] == "https://plex.example/library/metadata/1/thumb"
    assert "heist" in inception["summary"]
    get_settings.cache_clear()
```

- [ ] **Step 2: Run the full test suite**

Run: `cd backend && pytest -v`
Expected: PASS — every test file from backend-core and this plan passes (≈55 tests total).

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_ingestion_integration.py
git commit -m "test: add end-to-end ingestion integration flow"
```
