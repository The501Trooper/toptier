import pytest
import respx
from httpx import Response

from app.config import get_settings


@pytest.fixture(name="tmdb_key")
def tmdb_key_fixture(monkeypatch):
    """The real .env has no provider keys, so supply one for the search path."""
    get_settings.cache_clear()
    monkeypatch.setenv("TMDB_API_KEY", "test-key")
    yield
    get_settings.cache_clear()

TMDB_MOVIE = "https://api.themoviedb.org/3/search/movie"
OPENLIBRARY = "https://openlibrary.org/search.json"


def _tmdb(results):
    return respx.get(TMDB_MOVIE).mock(return_value=Response(200, json={"results": results}))


@respx.mock
def test_search_returns_candidates_for_the_collections_media_type(auth_client, make_collection, tmdb_key):
    movies = make_collection("Movies", "movie")
    _tmdb([{"id": 1, "title": "Inception", "release_date": "2010-07-15", "poster_path": "/a.jpg"}])

    resp = auth_client.get(f"/api/search?collection_id={movies}&q=inception")

    assert resp.status_code == 200
    body = resp.json()
    assert body[0]["title"] == "Inception"
    assert body[0]["year"] == 2010
    assert body[0]["already_in_collection"] is False


@respx.mock
def test_search_flags_titles_already_in_the_collection(auth_client, make_collection, tmdb_key):
    movies = make_collection("Movies", "movie")
    auth_client.post(
        "/api/media",
        json={"title": "Inception", "media_type": "movie", "collection_id": movies, "tags": []},
    )
    _tmdb([{"id": 1, "title": "Inception", "release_date": "2010-07-15"}])

    resp = auth_client.get(f"/api/search?collection_id={movies}&q=inception")

    # Adding again would create a second row, since POST /api/media does not
    # dedupe; the UI needs to know so it can say so instead.
    assert resp.json()[0]["already_in_collection"] is True


@respx.mock
def test_search_uses_the_collections_type_not_a_caller_supplied_one(auth_client, make_collection):
    books = make_collection("Books", "book")
    respx.get(OPENLIBRARY).mock(
        return_value=Response(200, json={"docs": [{"title": "Dune", "first_publish_year": 1965}]})
    )

    resp = auth_client.get(f"/api/search?collection_id={books}&q=dune")

    # A books collection must search books; anything else could only produce
    # items the collection will refuse.
    assert resp.status_code == 200
    assert resp.json()[0]["title"] == "Dune"


@respx.mock
def test_a_missing_provider_key_is_reported_clearly(auth_client, make_collection, monkeypatch):
    from app.config import get_settings

    get_settings.cache_clear()
    monkeypatch.setenv("TMDB_API_KEY", "")
    movies = make_collection("Movies", "movie")

    resp = auth_client.get(f"/api/search?collection_id={movies}&q=inception")

    assert resp.status_code == 400
    assert "TMDB_API_KEY" in resp.json()["detail"]
    get_settings.cache_clear()


def test_search_requires_a_query(auth_client, make_collection):
    movies = make_collection("Movies", "movie")
    assert auth_client.get(f"/api/search?collection_id={movies}&q=").status_code == 422


def test_search_requires_ownership_of_the_collection(auth_client, client, make_collection):
    movies = make_collection("Movies", "movie")
    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})

    assert client.get(f"/api/search?collection_id={movies}&q=inception").status_code == 404


def test_search_requires_auth(client):
    assert client.get("/api/search?collection_id=1&q=x").status_code == 401
