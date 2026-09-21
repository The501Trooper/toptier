"""Search external catalogues for titles to add to a collection.

The enrichment providers already call these same endpoints, but they take
``results[0]`` and keep only the artwork and summary. Picking a title needs the
whole shortlist, and enough of each row to tell two similarly-named films
apart — which is what the year is for.
"""

import httpx

MAX_RESULTS = 20
REQUEST_TIMEOUT = 10.0

TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"
OPENLIBRARY_COVER = "https://covers.openlibrary.org/b/id/{cover_id}-L.jpg"


class SearchProviderUnavailableError(Exception):
    """The catalogue could not be searched — as distinct from finding nothing."""


def _year(value: str | int | None) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and len(value) >= 4 and value[:4].isdigit():
        return int(value[:4])
    return None


def _get(client: httpx.Client, url: str, params: dict, provider: str) -> dict:
    try:
        resp = client.get(url, params=params, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as exc:
        raise SearchProviderUnavailableError(
            f"{provider} could not be reached. Try again in a moment."
        ) from exc


def _require_key(settings: dict, name: str, provider: str, where: str) -> str:
    key = settings.get(name)
    if not key:
        # An empty list here would read as "no such title" and send someone
        # hunting for a spelling mistake that is not there.
        raise SearchProviderUnavailableError(
            f"Searching {provider} needs an API key. Set {name.upper()} on the server — free from {where}."
        )
    return key


def _search_tmdb(client: httpx.Client, media_type: str, query: str, settings: dict) -> list[dict]:
    key = _require_key(settings, "tmdb_api_key", "TMDB", "themoviedb.org/settings/api")
    kind = "movie" if media_type == "movie" else "tv"
    data = _get(
        client,
        f"https://api.themoviedb.org/3/search/{kind}",
        {"api_key": key, "query": query, "include_adult": "false"},
        "TMDB",
    )

    results = []
    for row in data.get("results", []):
        # Films carry title/release_date; series carry name/first_air_date.
        title = row.get("title") or row.get("name")
        if not title:
            continue
        poster_path = row.get("poster_path")
        results.append(
            {
                "title": title,
                "year": _year(row.get("release_date") or row.get("first_air_date")),
                "summary": row.get("overview") or None,
                "poster_url": f"{TMDB_IMAGE_BASE}{poster_path}" if poster_path else None,
                "tags": [],
                "external_ids": {"tmdb_id": row["id"]} if row.get("id") else None,
            }
        )
    return results


def _search_rawg(client: httpx.Client, query: str, settings: dict) -> list[dict]:
    key = _require_key(settings, "rawg_api_key", "RAWG", "rawg.io/apidocs")
    data = _get(client, "https://api.rawg.io/api/games", {"key": key, "search": query}, "RAWG")

    results = []
    for row in data.get("results", []):
        if not row.get("name"):
            continue
        results.append(
            {
                "title": row["name"],
                "year": _year(row.get("released")),
                # RAWG omits descriptions from list results; enrichment fills
                # them in later if a key is configured for it.
                "summary": None,
                "poster_url": row.get("background_image"),
                "tags": [g["name"] for g in row.get("genres", []) if g.get("name")],
                "external_ids": {"rawg_id": row["id"]} if row.get("id") else None,
            }
        )
    return results


def _search_openlibrary(client: httpx.Client, query: str) -> list[dict]:
    data = _get(
        client,
        "https://openlibrary.org/search.json",
        {"title": query, "limit": MAX_RESULTS},
        "Open Library",
    )

    results = []
    for row in data.get("docs", []):
        if not row.get("title"):
            continue
        cover_id = row.get("cover_i")
        authors = row.get("author_name") or []
        results.append(
            {
                "title": row["title"],
                "year": _year(row.get("first_publish_year")),
                "summary": None,
                "poster_url": OPENLIBRARY_COVER.format(cover_id=cover_id) if cover_id else None,
                # The author is the thing that tells two identically titled
                # books apart, so it is worth carrying as a tag.
                "tags": authors[:1],
                "external_ids": {"openlibrary_key": row["key"]} if row.get("key") else None,
            }
        )
    return results


def search_titles(client: httpx.Client, media_type: str, query: str, settings: dict) -> list[dict]:
    if media_type in ("movie", "tv"):
        results = _search_tmdb(client, media_type, query, settings)
    elif media_type == "game":
        results = _search_rawg(client, query, settings)
    elif media_type == "book":
        results = _search_openlibrary(client, query)
    else:
        raise SearchProviderUnavailableError(f"No catalogue is configured for '{media_type}'.")

    return results[:MAX_RESULTS]
