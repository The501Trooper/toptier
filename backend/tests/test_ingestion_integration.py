# backend/tests/test_ingestion_integration.py
import respx
from httpx import Response


def _connect_and_mock_plex(auth_client):
    respx.get("https://plex.example:32400/identity").mock(return_value=Response(200, json={}))
    auth_client.post(
        "/api/integrations/plex/connection",
        json={"server_url": "https://plex.example:32400", "token": "tok"},
    )
    respx.get("https://plex.example:32400/library/sections/1/all").mock(
        return_value=Response(
            200,
            json={
                "MediaContainer": {
                    "Metadata": [
                        {
                            "title": "Inception",
                            "type": "movie",
                            "summary": "A heist within a dream.",
                            "thumb": "/library/metadata/1/thumb",
                            "Genre": [{"tag": "Sci-Fi"}, {"tag": "Thriller"}],
                        },
                        {
                            "title": "Breaking Bad",
                            "type": "show",
                            "summary": "A chemistry teacher turns to manufacturing drugs.",
                            "thumb": "/library/metadata/2/thumb",
                            "Genre": [{"tag": "Crime"}, {"tag": "Drama"}],
                        },
                    ]
                }
            },
        )
    )


@respx.mock
def test_connectors_and_file_import_populate_catalog(auth_client, make_collection):
    movies = make_collection("Movies", "movie")
    games = make_collection("Games", "game")
    books = make_collection("Books", "book")
    _connect_and_mock_plex(auth_client)
    plex_resp = auth_client.post("/api/ingest/plex", json={"section_keys": ["1"], "collection_id": movies})
    assert plex_resp.status_code == 200
    assert len(plex_resp.json()) == 2

    # Steam now reads a real library, so the account needs a connection and
    # the API has to be mocked like every other outbound call in this test.
    respx.get("https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/").mock(
        return_value=Response(200, json={"response": {"steamid": "76561197960265729", "success": 1}})
    )
    respx.get("https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/").mock(
        return_value=Response(
            200,
            json={"response": {"game_count": 1, "games": [{"appid": 620, "name": "Portal 2", "playtime_forever": 5}]}},
        )
    )
    connect = auth_client.post(
        "/api/integrations/steam/connection", json={"profile": "example_user", "api_key": "key"}
    )
    assert connect.status_code == 200

    steam_resp = auth_client.post("/api/ingest/steam", json={"collection_id": games})
    assert steam_resp.status_code == 200

    trakt_resp = auth_client.post("/api/ingest/trakt", json={"collection_id": movies})
    assert trakt_resp.status_code == 200

    respx.get("https://openlibrary.org/search.json").mock(return_value=Response(200, json={"docs": []}))
    file_resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.json", b'[{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]', "application/json")},
        data={"collection_id": str(books)},
    )
    assert file_resp.status_code == 200
    assert len(file_resp.json()["imported"]) == 1

    catalog = auth_client.get("/api/media").json()
    titles = {i["title"] for i in catalog}
    # Cyberpunk 2077 came from the old Steam fixture; the connector now reads a
    # real library, so the games present are whatever the mocked API returned.
    assert {"Inception", "Breaking Bad", "Portal 2", "The Matrix", "The Wire", "Dune"} <= titles


@respx.mock
def test_ingest_endpoints_reject_unowned_collection(auth_client, client, make_collection):
    movies = make_collection("Movies", "movie")
    games = make_collection("Games", "game")
    _connect_and_mock_plex(auth_client)

    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})

    plex_resp = client.post("/api/ingest/plex", json={"section_keys": ["1"], "collection_id": movies})
    assert plex_resp.status_code == 404

    steam_resp = client.post("/api/ingest/steam", json={"collection_id": games})
    assert steam_resp.status_code == 404

    trakt_resp = client.post("/api/ingest/trakt", json={"collection_id": movies})
    assert trakt_resp.status_code == 404


@respx.mock
def test_plex_import_only_adds_matching_media_type_to_collection(auth_client, make_collection):
    movies = make_collection("Movies", "movie")
    _connect_and_mock_plex(auth_client)

    plex_resp = auth_client.post("/api/ingest/plex", json={"section_keys": ["1"], "collection_id": movies})
    assert plex_resp.status_code == 200
    returned_items = plex_resp.json()
    assert {i["title"] for i in returned_items} == {"Inception", "Breaking Bad"}

    catalog = auth_client.get("/api/media").json()
    titles = {i["title"] for i in catalog}
    assert {"Inception", "Breaking Bad"} <= titles

    collections = auth_client.get("/api/collections").json()
    movies_collection = next(c for c in collections if c["id"] == movies)
    assert movies_collection["item_count"] == 1


@respx.mock
def test_connector_data_is_not_overwritten_by_enrichment(auth_client, monkeypatch, make_collection, session):
    from app.config import get_settings

    movies = make_collection("Movies", "movie")
    monkeypatch.setenv("TMDB_API_KEY", "fake-key")
    get_settings.cache_clear()
    respx.get("https://api.themoviedb.org/3/search/movie").mock(
        return_value=Response(200, json={"results": [{"poster_path": "/wrong.jpg", "overview": "Wrong overview."}]})
    )
    _connect_and_mock_plex(auth_client)

    resp = auth_client.post("/api/ingest/plex", json={"section_keys": ["1"], "collection_id": movies})
    items = resp.json()
    inception = next(i for i in items if i["title"] == "Inception")

    # Plex already supplies a poster_url and summary, so the TMDb mock above
    # must never be consulted for this item.
    from sqlmodel import select

    from app.models import MediaItem

    stored = session.exec(select(MediaItem).where(MediaItem.title == "Inception")).one()
    assert stored.poster_url == "https://plex.example:32400/library/metadata/1/thumb"
    # The browser is only ever given the cached copy's address.
    assert inception["poster_url"].startswith(f"/api/media/{stored.id}/poster?v=")
    assert "heist" in inception["summary"]
    get_settings.cache_clear()
