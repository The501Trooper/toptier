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
