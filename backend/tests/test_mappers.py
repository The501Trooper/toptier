from app.ingestion.mappers import map_plex_item, map_steam_item, map_trakt_item


def test_map_plex_item_movie():
    raw = {
        "title": "Inception", "type": "movie", "summary": "A heist within a dream.",
        "thumb": "http://plex/inception.jpg", "Genre": [{"tag": "Sci-Fi"}, {"tag": "Thriller"}],
    }
    result = map_plex_item(raw)
    assert result == {
        "title": "Inception", "media_type": "movie", "summary": "A heist within a dream.",
        "poster_url": "http://plex/inception.jpg", "tags": ["Sci-Fi", "Thriller"],
        "source": "plex", "external_ids": None,
    }


def test_map_plex_item_show_becomes_tv():
    result = map_plex_item({"title": "Breaking Bad", "type": "show", "Genre": []})
    assert result["media_type"] == "tv"


def test_map_steam_item():
    raw = {
        "appid": 620, "name": "Portal 2", "short_description": "A puzzle game.",
        "header_image": "http://steam/620.jpg", "genres": [{"description": "Puzzle"}],
    }
    result = map_steam_item(raw)
    assert result == {
        "title": "Portal 2", "media_type": "game", "summary": "A puzzle game.",
        "poster_url": "http://steam/620.jpg", "tags": ["Puzzle"],
        "source": "steam", "external_ids": {"steam_appid": 620},
    }


def test_map_trakt_item_movie():
    raw = {
        "movie": {
            "title": "The Matrix", "overview": "A hacker learns the truth.",
            "genres": ["action", "sci-fi"], "images": {"poster": {"full": "http://trakt/matrix.jpg"}},
        }
    }
    result = map_trakt_item(raw)
    assert result == {
        "title": "The Matrix", "media_type": "movie", "summary": "A hacker learns the truth.",
        "poster_url": "http://trakt/matrix.jpg", "tags": ["action", "sci-fi"],
        "source": "trakt", "external_ids": None,
    }


def test_map_trakt_item_show():
    raw = {"show": {"title": "The Wire", "overview": "Baltimore crime.", "genres": ["drama"]}}
    result = map_trakt_item(raw)
    assert result["media_type"] == "tv"
    assert result["poster_url"] is None


def test_map_steam_owned_game_uses_cdn_art_and_playtime_tag():
    from app.ingestion.mappers import map_steam_owned_game

    mapped = map_steam_owned_game(
        {"appid": 620, "name": "Portal 2", "playtime_forever": 300, "img_icon_url": "abc"}
    )

    assert mapped["title"] == "Portal 2"
    assert mapped["media_type"] == "game"
    assert mapped["source"] == "steam"
    assert mapped["external_ids"] == {"steam_appid": 620}
    # Portrait art derived from the appid — no per-title artwork lookup.
    assert mapped["poster_url"] == (
        "https://cdn.cloudflare.steamstatic.com/steam/apps/620/library_600x900.jpg"
    )
    # Steam's owned-games response carries no genres, so playtime is the only
    # thing available to make the tag filter useful on a games collection.
    assert mapped["tags"] == ["played"]
    assert mapped["playtime_minutes"] == 300


def test_map_steam_owned_game_tags_an_unplayed_game():
    from app.ingestion.mappers import map_steam_owned_game

    mapped = map_steam_owned_game({"appid": 10, "name": "Counter-Strike", "playtime_forever": 0})

    assert mapped["tags"] == ["unplayed"]
    assert mapped["playtime_minutes"] == 0


def test_map_steam_owned_game_tolerates_a_missing_playtime():
    from app.ingestion.mappers import map_steam_owned_game

    mapped = map_steam_owned_game({"appid": 10, "name": "Counter-Strike"})

    assert mapped["tags"] == ["unplayed"]
    assert mapped["playtime_minutes"] == 0
