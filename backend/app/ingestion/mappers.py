from app.ingestion import steam_client


def map_plex_item(raw: dict) -> dict:
    return {
        "title": raw["title"],
        "media_type": "movie" if raw.get("type") == "movie" else "tv",
        "summary": raw.get("summary"),
        "poster_url": raw.get("thumb"),
        "tags": [g["tag"] for g in raw.get("Genre", [])],
        "source": "plex",
        "external_ids": None,
    }


def map_steam_item(raw: dict) -> dict:
    return {
        "title": raw["name"],
        "media_type": "game",
        "summary": raw.get("short_description"),
        "poster_url": raw.get("header_image"),
        "tags": [g["description"] for g in raw.get("genres", [])],
        "source": "steam",
        "external_ids": {"steam_appid": raw["appid"]},
    }


def map_trakt_item(raw: dict) -> dict:
    is_movie = "movie" in raw
    inner = raw["movie"] if is_movie else raw["show"]
    poster = (inner.get("images") or {}).get("poster", {}).get("full")
    return {
        "title": inner["title"],
        "media_type": "movie" if is_movie else "tv",
        "summary": inner.get("overview"),
        "poster_url": poster,
        "tags": inner.get("genres", []),
        "source": "trakt",
        "external_ids": None,
    }


def map_steam_owned_game(raw: dict) -> dict:
    """Map one entry of IPlayerService/GetOwnedGames.

    This is a different shape from the storefront payload map_steam_item
    handles: owned-games rows carry an appid, a name and playtime, but no
    description, genres or artwork.
    """
    playtime = raw.get("playtime_forever") or 0
    return {
        "title": raw["name"],
        "media_type": "game",
        "summary": None,
        "poster_url": steam_client.library_art_url(raw["appid"]),
        "tags": ["played" if playtime > 0 else "unplayed"],
        "source": "steam",
        "external_ids": {"steam_appid": raw["appid"]},
        "playtime_minutes": playtime,
    }
