import pytest
import respx
from httpx import Response

from app.ingestion.connectors import PlexNotConnectedError, run_plex_import, run_steam_import, run_trakt_import
from app.models import PlexConnection, User


def _make_user(session):
    user = User(username="plextester", password_hash="x")
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _mock_plex_section(section_key="1"):
    respx.get(f"https://plex.example:32400/library/sections/{section_key}/all").mock(
        return_value=Response(
            200,
            json={
                "MediaContainer": {
                    "Metadata": [
                        {
                            "title": "Inception",
                            "type": "movie",
                            "summary": "Dreams.",
                            "thumb": "/library/metadata/1/thumb",
                            "Genre": [{"tag": "Sci-Fi"}],
                        },
                        {
                            "title": "Breaking Bad",
                            "type": "show",
                            "summary": "Drugs.",
                            "thumb": "/library/metadata/2/thumb",
                            "Genre": [{"tag": "Crime"}],
                        },
                    ]
                }
            },
        )
    )


def test_run_plex_import_raises_when_not_connected(session):
    user = _make_user(session)
    with pytest.raises(PlexNotConnectedError):
        run_plex_import(session, user, ["1"])


@respx.mock
def test_run_plex_import_creates_items_from_server(session):
    user = _make_user(session)
    session.add(PlexConnection(user_id=user.id, server_url="https://plex.example:32400", token="tok"))
    session.commit()
    _mock_plex_section()

    items = run_plex_import(session, user, ["1"])
    titles = {i.title for i in items}
    assert "Inception" in titles
    assert "Breaking Bad" in titles
    assert all(i.source == "plex" for i in items)


@respx.mock
def test_run_plex_import_is_idempotent(session):
    user = _make_user(session)
    session.add(PlexConnection(user_id=user.id, server_url="https://plex.example:32400", token="tok"))
    session.commit()
    _mock_plex_section()

    first = run_plex_import(session, user, ["1"])
    second = run_plex_import(session, user, ["1"])
    assert {i.id for i in first} == {i.id for i in second}


def test_run_steam_import_creates_game_items(session):
    items = run_steam_import(session)
    assert all(i.media_type == "game" for i in items)
    assert any(i.external_ids and i.external_ids.get("steam_appid") == 620 for i in items)


def test_run_trakt_import_creates_movie_and_tv_items(session):
    items = run_trakt_import(session)
    media_types = {i.media_type for i in items}
    assert media_types == {"movie", "tv"}
