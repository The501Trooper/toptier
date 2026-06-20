from app.ingestion.connectors import run_plex_import, run_steam_import, run_trakt_import


def test_run_plex_import_creates_items_from_fixture(session):
    items = run_plex_import(session)
    titles = {i.title for i in items}
    assert "Inception" in titles
    assert "Breaking Bad" in titles
    assert all(i.source == "plex" for i in items)


def test_run_plex_import_is_idempotent(session):
    first = run_plex_import(session)
    second = run_plex_import(session)
    assert {i.id for i in first} == {i.id for i in second}


def test_run_steam_import_creates_game_items(session):
    items = run_steam_import(session)
    assert all(i.media_type == "game" for i in items)
    assert any(i.external_ids and i.external_ids.get("steam_appid") == 620 for i in items)


def test_run_trakt_import_creates_movie_and_tv_items(session):
    items = run_trakt_import(session)
    media_types = {i.media_type for i in items}
    assert media_types == {"movie", "tv"}
