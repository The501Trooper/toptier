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
