import pytest
import respx
from httpx import Response

from app.collections_service import create_collection
from app.ingestion.connectors import (
    PlexNotConnectedError,
    SteamNotConnectedError,
    run_plex_import,
    run_steam_import,
    run_trakt_import,
)
from app.models import CollectionItem, MediaItem, MediaType, PlexConnection, SteamConnection, User
from sqlmodel import select


def _make_user(session):
    user = User(username="plextester", password_hash="x")
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _make_collection(session, user, media_type=MediaType.movie):
    return create_collection(session, user.id, "Test", media_type)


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
    collection = _make_collection(session, user)
    with pytest.raises(PlexNotConnectedError):
        run_plex_import(session, user, ["1"], collection.id)


@respx.mock
def test_run_plex_import_creates_items_from_server_and_adds_to_collection(session):
    user = _make_user(session)
    collection = _make_collection(session, user)
    session.add(PlexConnection(user_id=user.id, server_url="https://plex.example:32400", token="tok"))
    session.commit()
    _mock_plex_section()

    items = run_plex_import(session, user, ["1"], collection.id)
    titles = {i.title for i in items}
    assert "Inception" in titles
    assert "Breaking Bad" in titles
    assert all(i.source == "plex" for i in items)

    # Collection is movie-only, so the "Breaking Bad" tv item is catalogued but not added.
    membership = session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection.id)).all()
    assert len(membership) == 1


@respx.mock
def test_run_plex_import_is_idempotent(session):
    user = _make_user(session)
    collection = _make_collection(session, user)
    session.add(PlexConnection(user_id=user.id, server_url="https://plex.example:32400", token="tok"))
    session.commit()
    _mock_plex_section()

    first = run_plex_import(session, user, ["1"], collection.id)
    second = run_plex_import(session, user, ["1"], collection.id)
    assert {i.id for i in first} == {i.id for i in second}

    membership = session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection.id)).all()
    assert len(membership) == 1


@respx.mock
def test_run_plex_import_filters_collection_membership_by_media_type(session):
    user = _make_user(session)
    collection = _make_collection(session, user, MediaType.movie)
    session.add(PlexConnection(user_id=user.id, server_url="https://plex.example:32400", token="tok"))
    session.commit()
    _mock_plex_section()

    items = run_plex_import(session, user, ["1"], collection.id)
    # Both movie and tv items land in the shared catalog.
    titles = {i.title for i in items}
    assert titles == {"Inception", "Breaking Bad"}

    # Only the movie item is added to the movie-only collection.
    membership = session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection.id)).all()
    assert len(membership) == 1
    added_item = session.get(MediaItem, membership[0].media_item_id)
    assert added_item.title == "Inception"
    assert added_item.media_type == "movie"


@respx.mock
def test_run_steam_import_creates_game_items(session):
    user = _make_user(session)
    collection = _make_collection(session, user, MediaType.game)
    session.add(SteamConnection(user_id=user.id, steam_id="76561197960265729", api_key="key"))
    session.commit()
    respx.get("https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/").mock(
        return_value=Response(
            200,
            json={"response": {"game_count": 1, "games": [{"appid": 620, "name": "Portal 2", "playtime_forever": 10}]}},
        )
    )

    items = run_steam_import(session, user, collection.id)

    assert all(i.media_type == "game" for i in items)
    assert any(i.external_ids and i.external_ids.get("steam_appid") == 620 for i in items)


def test_run_steam_import_without_a_connection_is_an_error(session):
    user = _make_user(session)
    collection = _make_collection(session, user, MediaType.game)
    with pytest.raises(SteamNotConnectedError):
        run_steam_import(session, user, collection.id)


def test_run_trakt_import_creates_movie_and_tv_items(session):
    user = _make_user(session)
    collection = _make_collection(session, user, MediaType.movie)
    items = run_trakt_import(session, collection.id)
    media_types = {i.media_type for i in items}
    assert media_types == {"movie", "tv"}
