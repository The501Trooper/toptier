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
