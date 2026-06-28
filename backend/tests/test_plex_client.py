import respx
from httpx import Client, Response

from app.ingestion.plex_client import fetch_section_items, list_sections, verify_connection


@respx.mock
def test_verify_connection_returns_true_on_success():
    respx.get("https://plex.example:32400/identity").mock(return_value=Response(200, json={}))
    with Client() as client:
        assert verify_connection(client, "https://plex.example:32400", "tok") is True


@respx.mock
def test_verify_connection_returns_false_on_failure():
    respx.get("https://plex.example:32400/identity").mock(return_value=Response(401))
    with Client() as client:
        assert verify_connection(client, "https://plex.example:32400", "tok") is False


@respx.mock
def test_verify_connection_returns_false_on_connection_error():
    respx.get("https://plex.example:32400/identity").mock(side_effect=Exception("boom"))
    with Client() as client:
        assert verify_connection(client, "https://plex.example:32400", "tok") is False


@respx.mock
def test_list_sections_filters_to_movie_and_show_types():
    respx.get("https://plex.example:32400/library/sections").mock(
        return_value=Response(
            200,
            json={
                "MediaContainer": {
                    "Directory": [
                        {"key": "1", "title": "Movies", "type": "movie"},
                        {"key": "2", "title": "TV Shows", "type": "show"},
                        {"key": "3", "title": "Music", "type": "artist"},
                    ]
                }
            },
        )
    )
    with Client() as client:
        sections = list_sections(client, "https://plex.example:32400", "tok")
    assert sections == [
        {"key": "1", "title": "Movies", "type": "movie"},
        {"key": "2", "title": "TV Shows", "type": "show"},
    ]


@respx.mock
def test_fetch_section_items_resolves_relative_thumb_to_absolute_url():
    respx.get("https://plex.example:32400/library/sections/1/all").mock(
        return_value=Response(
            200,
            json={
                "MediaContainer": {
                    "Metadata": [
                        {
                            "title": "Inception",
                            "type": "movie",
                            "summary": "Dreams.",
                            "thumb": "/library/metadata/1/thumb/1700000000",
                            "Genre": [{"tag": "Sci-Fi"}],
                        }
                    ]
                }
            },
        )
    )
    with Client() as client:
        items = fetch_section_items(client, "https://plex.example:32400", "tok", "1")
    assert items == [
        {
            "title": "Inception",
            "type": "movie",
            "summary": "Dreams.",
            "thumb": "https://plex.example:32400/library/metadata/1/thumb/1700000000?X-Plex-Token=tok",
            "Genre": [{"tag": "Sci-Fi"}],
        }
    ]


@respx.mock
def test_fetch_section_items_leaves_missing_thumb_as_none():
    respx.get("https://plex.example:32400/library/sections/1/all").mock(
        return_value=Response(200, json={"MediaContainer": {"Metadata": [{"title": "No Poster", "type": "movie"}]}})
    )
    with Client() as client:
        items = fetch_section_items(client, "https://plex.example:32400", "tok", "1")
    assert items[0]["thumb"] is None
