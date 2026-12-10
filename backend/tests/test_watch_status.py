import pytest
import respx
from httpx import Response
from sqlmodel import select

from app.ingestion.connectors import run_plex_import, run_plex_sync, run_steam_import, run_steam_sync
from app.models import Collection, CollectionItem, MediaItem, PlexConnection, SteamConnection, User

OWNED_URL = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"
PLEX = "http://plex.local:32400"


@pytest.fixture(name="user")
def user_fixture(session):
    user = User(username="tester", password_hash="x")
    session.add(user)
    session.commit()
    session.refresh(user)
    session.add(SteamConnection(user_id=user.id, steam_id="76561197960265729", api_key="key"))
    session.add(PlexConnection(user_id=user.id, server_url=PLEX, token="tok"))
    session.commit()
    return user


def _collection(session, user, name, media_type, parent_id=None):
    collection = Collection(user_id=user.id, name=name, media_type=media_type, parent_id=parent_id)
    session.add(collection)
    session.commit()
    session.refresh(collection)
    return collection


def _skipped(session, collection):
    rows = session.exec(
        select(CollectionItem, MediaItem)
        .where(CollectionItem.collection_id == collection.id)
        .where(CollectionItem.media_item_id == MediaItem.id)
    ).all()
    return {item.title: link.not_experienced for link, item in rows}


def _link(session, collection, title, media_type, not_experienced, source="manual"):
    item = MediaItem(title=title, media_type=media_type, source=source)
    session.add(item)
    session.flush()
    session.add(CollectionItem(collection_id=collection.id, media_item_id=item.id, not_experienced=not_experienced))
    session.commit()
    return item


def mock_steam(games):
    respx.get(OWNED_URL).mock(return_value=Response(200, json={"response": {"games": games}}))


def mock_plex(sections):
    """sections: {key: (type, [metadata])}"""
    respx.get(f"{PLEX}/library/sections").mock(
        return_value=Response(
            200,
            json={
                "MediaContainer": {
                    "Directory": [
                        {"key": key, "title": key, "type": kind} for key, (kind, _) in sections.items()
                    ]
                }
            },
        )
    )
    for key, (_, metadata) in sections.items():
        respx.get(f"{PLEX}/library/sections/{key}/all").mock(
            return_value=Response(200, json={"MediaContainer": {"Metadata": metadata}})
        )


GAMES = [
    {"appid": 620, "name": "Portal 2", "playtime_forever": 300},
    {"appid": 10, "name": "Counter-Strike", "playtime_forever": 0},
]


@respx.mock
def test_steam_import_can_skip_unplayed_games(session, user):
    games = _collection(session, user, "Games", "game")
    mock_steam(GAMES)

    run_steam_import(session, user, games.id, skip_unplayed=True)

    assert _skipped(session, games) == {"Portal 2": False, "Counter-Strike": True}


@respx.mock
def test_steam_import_leaves_unplayed_games_ranked_by_default(session, user):
    games = _collection(session, user, "Games", "game")
    mock_steam(GAMES)

    run_steam_import(session, user, games.id)

    assert _skipped(session, games) == {"Portal 2": False, "Counter-Strike": False}


@respx.mock
def test_reimport_never_skips_a_title_already_in_the_collection(session, user):
    """It may have been played elsewhere: only new titles can start skipped."""
    games = _collection(session, user, "Games", "game")
    mock_steam(GAMES)
    run_steam_import(session, user, games.id)

    run_steam_import(session, user, games.id, skip_unplayed=True)

    assert _skipped(session, games)["Counter-Strike"] is False


@respx.mock
def test_plex_import_skips_unwatched_and_counts_a_partly_watched_show(session, user):
    movies = _collection(session, user, "Movies", "movie")
    shows = _collection(session, user, "Shows", "tv")
    mock_plex(
        {
            "1": ("movie", [{"title": "Heat", "type": "movie", "viewCount": 1}, {"title": "Dune", "type": "movie"}]),
            "2": ("show", [{"title": "Lost", "type": "show", "viewedLeafCount": 3, "leafCount": 121}]),
        }
    )

    run_plex_import(session, user, ["1"], movies.id, skip_unwatched=True)
    run_plex_import(session, user, ["2"], shows.id, skip_unwatched=True)

    assert _skipped(session, movies) == {"Heat": False, "Dune": True}
    assert _skipped(session, shows) == {"Lost": False}


@respx.mock
def test_steam_sync_unskips_newly_played_games_everywhere(session, user):
    games = _collection(session, user, "Games", "game")
    puzzle = _collection(session, user, "Puzzle", "game", parent_id=games.id)
    mock_steam(GAMES)
    run_steam_import(session, user, games.id, skip_unplayed=True)
    cs = session.exec(select(MediaItem).where(MediaItem.title == "Counter-Strike")).one()
    session.add(CollectionItem(collection_id=puzzle.id, media_item_id=cs.id, not_experienced=True))
    session.commit()

    respx.reset()
    mock_steam([{**GAMES[0]}, {**GAMES[1], "playtime_forever": 42}])
    unskipped = run_steam_sync(session, user)

    assert unskipped == ["Counter-Strike"]
    assert _skipped(session, games)["Counter-Strike"] is False
    assert _skipped(session, puzzle)["Counter-Strike"] is False


@respx.mock
def test_sync_never_skips_a_title_marked_as_seen(session, user):
    """Watched somewhere else counts: Plex saying unwatched changes nothing."""
    movies = _collection(session, user, "Movies", "movie")
    _link(session, movies, "Dune", "movie", not_experienced=False, source="plex")
    mock_plex({"1": ("movie", [{"title": "Dune", "type": "movie"}])})

    assert run_plex_sync(session, user) == []
    assert _skipped(session, movies) == {"Dune": False}


@respx.mock
def test_plex_sync_matches_titles_added_from_other_sources(session, user):
    movies = _collection(session, user, "Movies", "movie")
    shows = _collection(session, user, "Shows", "tv")
    _link(session, movies, "Heat", "movie", not_experienced=True, source="manual")
    _link(session, shows, "Lost", "tv", not_experienced=True, source="file_import")
    mock_plex(
        {
            "1": ("movie", [{"title": "heat", "type": "movie", "viewCount": 1}]),
            "2": ("show", [{"title": "Lost", "type": "show", "viewedLeafCount": 1}]),
        }
    )

    assert run_plex_sync(session, user) == ["Heat", "Lost"]
    assert _skipped(session, movies) == {"Heat": False}
    assert _skipped(session, shows) == {"Lost": False}


@respx.mock
def test_sync_only_touches_the_users_own_collections(session, user):
    other = User(username="other", password_hash="x")
    session.add(other)
    session.commit()
    theirs = _collection(session, other, "Games", "game")
    _link(session, theirs, "Portal 2", "game", not_experienced=True)
    mock_steam(GAMES)

    assert run_steam_sync(session, user) == []
    assert _skipped(session, theirs) == {"Portal 2": True}


def test_sync_endpoints_need_a_connection(auth_client):
    assert auth_client.post("/api/ingest/plex/sync").status_code == 400
    assert auth_client.post("/api/ingest/steam/sync").status_code == 400


@respx.mock
def test_plex_sync_tells_same_named_titles_apart_by_year(session, user):
    movies = _collection(session, user, "Movies", "movie")
    for year in (1984, 2021):
        item = MediaItem(title="Dune", media_type="movie", source="plex", year=year)
        session.add(item)
        session.flush()
        session.add(CollectionItem(collection_id=movies.id, media_item_id=item.id, not_experienced=True))
    session.commit()
    mock_plex({"1": ("movie", [{"title": "Dune", "type": "movie", "year": 2021, "viewCount": 1}])})

    run_plex_sync(session, user)

    rows = session.exec(
        select(CollectionItem, MediaItem)
        .where(CollectionItem.collection_id == movies.id)
        .where(CollectionItem.media_item_id == MediaItem.id)
    ).all()
    assert {item.year: link.not_experienced for link, item in rows} == {1984: True, 2021: False}
