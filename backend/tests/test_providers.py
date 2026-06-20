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
