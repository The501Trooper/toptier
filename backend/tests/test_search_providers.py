import pytest
import respx
from httpx import Client, Response

from app.ingestion.search import (
    SearchProviderUnavailableError,
    search_titles,
)

TMDB_MOVIE = "https://api.themoviedb.org/3/search/movie"
TMDB_TV = "https://api.themoviedb.org/3/search/tv"
RAWG = "https://api.rawg.io/api/games"
OPENLIBRARY = "https://openlibrary.org/search.json"


@respx.mock
def test_movie_search_returns_candidates_with_year_and_poster():
    respx.get(TMDB_MOVIE).mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {
                        "id": 27205,
                        "title": "Inception",
                        "release_date": "2010-07-15",
                        "overview": "A thief who steals corporate secrets.",
                        "poster_path": "/abc.jpg",
                        "genre_ids": [28, 878],
                    }
                ]
            },
        )
    )
    with Client() as client:
        results = search_titles(client, "movie", "inception", {"tmdb_api_key": "key"})

    assert len(results) == 1
    r = results[0]
    assert r["title"] == "Inception"
    assert r["year"] == 2010
    assert r["summary"].startswith("A thief")
    assert r["poster_url"] == "https://image.tmdb.org/t/p/w500/abc.jpg"
    assert r["external_ids"] == {"tmdb_id": 27205}


@respx.mock
def test_tv_search_uses_the_tv_endpoint_and_its_field_names():
    route = respx.get(TMDB_TV).mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {
                        "id": 1438,
                        "name": "The Wire",
                        "first_air_date": "2002-06-02",
                        "overview": "Baltimore drug scene.",
                        "poster_path": "/wire.jpg",
                    }
                ]
            },
        )
    )
    with Client() as client:
        results = search_titles(client, "tv", "the wire", {"tmdb_api_key": "key"})

    # TV results carry name/first_air_date, not title/release_date.
    assert route.called
    assert results[0]["title"] == "The Wire"
    assert results[0]["year"] == 2002


@respx.mock
def test_game_search_maps_rawg_fields():
    respx.get(RAWG).mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {
                        "id": 4200,
                        "name": "Hades",
                        "released": "2020-09-17",
                        "background_image": "https://rawg.example/hades.jpg",
                        "genres": [{"name": "Action"}, {"name": "Indie"}],
                    }
                ]
            },
        )
    )
    with Client() as client:
        results = search_titles(client, "game", "hades", {"rawg_api_key": "key"})

    assert results[0]["title"] == "Hades"
    assert results[0]["year"] == 2020
    assert results[0]["tags"] == ["Action", "Indie"]


@respx.mock
def test_book_search_needs_no_api_key():
    respx.get(OPENLIBRARY).mock(
        return_value=Response(
            200,
            json={
                "docs": [
                    {
                        "title": "Dune",
                        "author_name": ["Frank Herbert"],
                        "first_publish_year": 1965,
                        "cover_i": 12345,
                    }
                ]
            },
        )
    )
    with Client() as client:
        results = search_titles(client, "book", "dune", {})

    assert results[0]["title"] == "Dune"
    assert results[0]["year"] == 1965
    assert "Frank Herbert" in results[0]["tags"]
    assert results[0]["poster_url"] == "https://covers.openlibrary.org/b/id/12345-L.jpg"


def test_missing_api_key_is_an_explicit_error_not_an_empty_result():
    # Returning [] would read as "no such film" and send someone hunting for a
    # spelling mistake that is not there.
    with Client() as client:
        with pytest.raises(SearchProviderUnavailableError) as exc:
            search_titles(client, "movie", "inception", {})

    assert "TMDB_API_KEY" in str(exc.value)


@respx.mock
def test_a_provider_outage_surfaces_rather_than_looking_like_no_matches():
    respx.get(TMDB_MOVIE).mock(return_value=Response(503))
    with Client() as client:
        with pytest.raises(SearchProviderUnavailableError):
            search_titles(client, "movie", "inception", {"tmdb_api_key": "key"})


@respx.mock
def test_results_without_a_title_are_skipped():
    respx.get(TMDB_MOVIE).mock(
        return_value=Response(200, json={"results": [{"id": 1}, {"id": 2, "title": "Real"}]})
    )
    with Client() as client:
        results = search_titles(client, "movie", "x", {"tmdb_api_key": "key"})

    assert [r["title"] for r in results] == ["Real"]


@respx.mock
def test_results_are_capped_so_one_broad_query_cannot_flood_the_ui():
    respx.get(TMDB_MOVIE).mock(
        return_value=Response(
            200, json={"results": [{"id": i, "title": f"Film {i}"} for i in range(50)]}
        )
    )
    with Client() as client:
        results = search_titles(client, "movie", "the", {"tmdb_api_key": "key"})

    assert len(results) == 20


def test_an_unknown_media_type_is_rejected():
    with Client() as client:
        with pytest.raises(SearchProviderUnavailableError):
            search_titles(client, "vinyl", "abbey road", {})
