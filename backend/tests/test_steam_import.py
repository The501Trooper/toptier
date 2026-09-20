import pytest
import respx
from httpx import Response
from sqlmodel import select

from app.ingestion.connectors import SteamNotConnectedError, run_steam_import
from app.ingestion.steam_client import SteamProfilePrivateError
from app.models import Collection, CollectionItem, MediaItem, SteamConnection, User

OWNED_URL = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"

LIBRARY = [
    {"appid": 620, "name": "Portal 2", "playtime_forever": 300},
    {"appid": 413150, "name": "Stardew Valley", "playtime_forever": 45},
    {"appid": 10, "name": "Counter-Strike", "playtime_forever": 0},
]


@pytest.fixture(name="games_setup")
def games_setup_fixture(session):
    user = User(username="tester", password_hash="x")
    session.add(user)
    session.commit()
    session.refresh(user)

    collection = Collection(user_id=user.id, name="Games", media_type="game")
    session.add(collection)
    session.add(SteamConnection(user_id=user.id, steam_id="76561197960265729", api_key="key"))
    session.commit()
    session.refresh(collection)
    return user, collection


def mock_library(games=LIBRARY):
    return respx.get(OWNED_URL).mock(
        return_value=Response(200, json={"response": {"game_count": len(games), "games": games}})
    )


@respx.mock
def test_run_steam_import_creates_items_and_adds_them_to_the_collection(session, games_setup):
    user, collection = games_setup
    mock_library()

    items = run_steam_import(session, user, collection.id)

    assert sorted(i.title for i in items) == ["Counter-Strike", "Portal 2", "Stardew Valley"]
    linked = session.exec(
        select(CollectionItem).where(CollectionItem.collection_id == collection.id)
    ).all()
    assert len(linked) == 3


@respx.mock
def test_run_steam_import_filters_by_minimum_playtime(session, games_setup):
    user, collection = games_setup
    mock_library()

    items = run_steam_import(session, user, collection.id, min_playtime_minutes=60)

    # Only Portal 2 clears an hour; the others must not be created at all.
    assert [i.title for i in items] == ["Portal 2"]
    assert session.exec(select(MediaItem)).all() != []
    assert sorted(i.title for i in session.exec(select(MediaItem)).all()) == ["Portal 2"]


@respx.mock
def test_run_steam_import_tags_by_playtime(session, games_setup):
    user, collection = games_setup
    mock_library()

    items = run_steam_import(session, user, collection.id)
    by_title = {i.title: i for i in items}

    assert by_title["Portal 2"].tags == ["played"]
    assert by_title["Counter-Strike"].tags == ["unplayed"]


@respx.mock
def test_run_steam_import_sets_cdn_art_without_extra_requests(session, games_setup):
    user, collection = games_setup
    mock_library()

    items = run_steam_import(session, user, collection.id)

    assert all("library_600x900.jpg" in i.poster_url for i in items)
    # One call for the library, and nothing per title.
    assert len(respx.calls) == 1


@respx.mock
def test_run_steam_import_is_idempotent(session, games_setup):
    user, collection = games_setup
    mock_library()

    run_steam_import(session, user, collection.id)
    run_steam_import(session, user, collection.id)

    # Re-importing a library must update rather than duplicate every game.
    assert len(session.exec(select(MediaItem)).all()) == 3
    linked = session.exec(
        select(CollectionItem).where(CollectionItem.collection_id == collection.id)
    ).all()
    assert len(linked) == 3


@respx.mock
def test_run_steam_import_surfaces_a_private_profile(session, games_setup):
    user, collection = games_setup
    respx.get(OWNED_URL).mock(return_value=Response(200, json={"response": {}}))

    with pytest.raises(SteamProfilePrivateError):
        run_steam_import(session, user, collection.id)


def test_run_steam_import_requires_a_connection(session):
    user = User(username="nosteam", password_hash="x")
    session.add(user)
    session.commit()
    session.refresh(user)
    collection = Collection(user_id=user.id, name="Games", media_type="game")
    session.add(collection)
    session.commit()
    session.refresh(collection)

    with pytest.raises(SteamNotConnectedError):
        run_steam_import(session, user, collection.id)
