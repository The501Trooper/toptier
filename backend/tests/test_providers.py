import respx
from httpx import Client, Response

from app.ingestion.providers import (
    lookup_omdb,
    lookup_openlibrary,
    lookup_rawg,
    lookup_steamgriddb,
    lookup_tmdb,
    lookup_tmdb_tv,
    lookup_tvdb,
)


@respx.mock
def test_lookup_tmdb_returns_poster_and_summary():
    respx.get("https://api.themoviedb.org/3/search/movie").mock(
        return_value=Response(200, json={"results": [{"poster_path": "/abc.jpg", "overview": "A movie."}]})
    )
    with Client() as client:
        result = lookup_tmdb(client, "fake-key", "Inception")
    assert result == {"poster_url": "https://image.tmdb.org/t/p/w500/abc.jpg", "summary": "A movie.", "year": None}


@respx.mock
def test_lookup_tmdb_tv_searches_shows_not_movies():
    # Searching the movie endpoint for "Stranger Things" returns an unrelated
    # film; shows must come from TMDB's TV search, which names its fields apart.
    respx.get("https://api.themoviedb.org/3/search/tv").mock(
        return_value=Response(
            200,
            json={"results": [{"name": "Stranger Things", "poster_path": "/st.jpg", "overview": "A show.", "first_air_date": "2016-07-15"}]},
        )
    )
    with Client() as client:
        result = lookup_tmdb_tv(client, "fake-key", "Stranger Things")
    assert result == {"poster_url": "https://image.tmdb.org/t/p/w500/st.jpg", "summary": "A show.", "year": 2016}


def test_tv_enrichment_uses_the_tv_search():
    from app.ingestion.enrichment import PROVIDER_CHAINS

    assert [fn for _, fn in PROVIDER_CHAINS["tv"]][0] is lookup_tmdb_tv
    assert lookup_tmdb not in [fn for _, fn in PROVIDER_CHAINS["tv"]]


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
def test_lookup_rawg_fetches_the_detail_endpoint_for_the_description():
    # RAWG's list response carries no description at all — only the per-game
    # detail endpoint does. An earlier version of this test mocked a list row
    # containing description_raw, a shape RAWG never returns, so it passed
    # while the provider could not actually produce a summary.
    respx.get("https://api.rawg.io/api/games").mock(
        return_value=Response(
            200,
            json={"results": [{"id": 4200, "name": "Portal 2", "background_image": "http://x/game.jpg"}]},
        )
    )
    respx.get("https://api.rawg.io/api/games/4200").mock(
        return_value=Response(200, json={"description_raw": "A game."})
    )
    with Client() as client:
        result = lookup_rawg(client, "fake-key", "Portal 2")
    assert result == {"poster_url": "http://x/game.jpg", "summary": "A game.", "year": None}


@respx.mock
def test_lookup_rawg_still_returns_the_poster_when_the_detail_call_fails():
    respx.get("https://api.rawg.io/api/games").mock(
        return_value=Response(
            200,
            json={"results": [{"id": 4200, "name": "Portal 2", "background_image": "http://x/game.jpg"}]},
        )
    )
    respx.get("https://api.rawg.io/api/games/4200").mock(return_value=Response(503))
    with Client() as client:
        result = lookup_rawg(client, "fake-key", "Portal 2")
    assert result == {"poster_url": "http://x/game.jpg", "summary": None, "year": None}


@respx.mock
def test_lookup_rawg_skips_the_detail_call_when_the_result_has_no_id():
    route = respx.get("https://api.rawg.io/api/games").mock(
        return_value=Response(200, json={"results": [{"background_image": "http://x/game.jpg"}]})
    )
    with Client() as client:
        result = lookup_rawg(client, "fake-key", "Portal 2")
    assert result == {"poster_url": "http://x/game.jpg", "summary": None, "year": None}
    assert route.call_count == 1


@respx.mock
def test_lookup_openlibrary_returns_poster_only():
    respx.get("https://openlibrary.org/search.json").mock(return_value=Response(200, json={"docs": [{"cover_i": 12345}]}))
    with Client() as client:
        result = lookup_openlibrary(client, None, "Dune")
    assert result == {"poster_url": "https://covers.openlibrary.org/b/id/12345-L.jpg", "summary": None, "year": None}


@respx.mock
def test_lookup_tvdb_returns_poster_and_summary():
    respx.get("https://api4.thetvdb.com/v4/search").mock(
        return_value=Response(200, json={"data": [{"image_url": "http://tvdb/poster.jpg", "overview": "A TV show."}]})
    )
    with Client() as client:
        result = lookup_tvdb(client, "fake-key", "Breaking Bad")
    assert result == {"poster_url": "http://tvdb/poster.jpg", "summary": "A TV show.", "year": None}
    assert respx.calls.last.request.headers["authorization"] == "Bearer fake-key"


@respx.mock
def test_lookup_steamgriddb_returns_poster():
    respx.get("https://www.steamgriddb.com/api/v2/search/autocomplete/Portal 2").mock(
        return_value=Response(200, json={"data": [{"id": 999}]})
    )
    respx.get("https://www.steamgriddb.com/api/v2/grids/game/999").mock(
        return_value=Response(200, json={"data": [{"url": "http://grid/poster.jpg"}]})
    )
    with Client() as client:
        result = lookup_steamgriddb(client, "fake-key", "Portal 2")
    assert result == {"poster_url": "http://grid/poster.jpg", "summary": None}


@respx.mock
def test_lookup_handles_http_error_gracefully():
    respx.get("https://api.themoviedb.org/3/search/movie").mock(return_value=Response(500))
    with Client() as client:
        result = lookup_tmdb(client, "fake-key", "Inception")
    assert result is None
