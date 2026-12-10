import re

from app.ingestion import steam_client

_YEAR = re.compile(r"\b(\d{4})\b")


def parse_year(value) -> int | None:
    """A four-digit year from an int or from any date-ish string
    ("2011", "2011-04-19", "19 Apr, 2011"); None when there isn't one."""
    if isinstance(value, int):
        return value if 1800 <= value <= 2200 else None
    if not value:
        return None
    match = _YEAR.search(str(value))
    return int(match.group(1)) if match else None


def plex_watched(raw: dict) -> bool:
    """Whether the connected Plex account has watched this.

    A movie carries viewCount once played. A show carries viewedLeafCount, its
    watched episodes; any at all counts, since even a few episodes are enough
    to have an opinion on a show.
    """
    if raw.get("type") == "show":
        return (raw.get("viewedLeafCount") or 0) > 0
    return (raw.get("viewCount") or 0) > 0


def map_plex_item(raw: dict) -> dict:
    return {
        "title": raw["title"],
        "media_type": "movie" if raw.get("type") == "movie" else "tv",
        "year": parse_year(raw.get("year")),
        "watched": plex_watched(raw),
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
        "year": parse_year((raw.get("release_date") or {}).get("date")),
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
        "year": parse_year(inner.get("year")),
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
        # The owned-games listing carries no release date.
        "year": None,
        "playtime_minutes": playtime,
        "watched": playtime > 0,
    }
