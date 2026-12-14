import httpx

from app.ingestion.mappers import parse_year


def _safe_get(client: httpx.Client, url: str, params: dict, headers: dict | None = None) -> dict | None:
    try:
        resp = client.get(url, params=params, headers=headers, timeout=3.0)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError:
        return None


def lookup_tmdb(client: httpx.Client, api_key: str, title: str) -> dict | None:
    data = _safe_get(client, "https://api.themoviedb.org/3/search/movie", {"api_key": api_key, "query": title})
    if not data or not data.get("results"):
        return None
    result = data["results"][0]
    poster_path = result.get("poster_path")
    return {
        "poster_url": f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else None,
        "summary": result.get("overview"),
        "year": parse_year(result.get("release_date")),
    }


def lookup_tmdb_tv(client: httpx.Client, api_key: str, title: str) -> dict | None:
    """TMDB's TV search. The movie search answers a show's name with whatever
    film shares it, and TV results use name/first_air_date, not title/release_date."""
    data = _safe_get(client, "https://api.themoviedb.org/3/search/tv", {"api_key": api_key, "query": title})
    if not data or not data.get("results"):
        return None
    result = data["results"][0]
    poster_path = result.get("poster_path")
    return {
        "poster_url": f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else None,
        "summary": result.get("overview"),
        "year": parse_year(result.get("first_air_date")),
    }


def lookup_omdb(client: httpx.Client, api_key: str, title: str) -> dict | None:
    data = _safe_get(client, "https://www.omdbapi.com/", {"apikey": api_key, "t": title})
    if not data or data.get("Response") == "False":
        return None
    return {
        "poster_url": data.get("Poster") if data.get("Poster") not in (None, "N/A") else None,
        "summary": data.get("Plot") if data.get("Plot") not in (None, "N/A") else None,
        "year": parse_year(data.get("Year")),
    }


def lookup_tvdb(client: httpx.Client, api_key: str, title: str) -> dict | None:
    headers = {"Authorization": f"Bearer {api_key}"}
    data = _safe_get(client, "https://api4.thetvdb.com/v4/search", {"query": title, "type": "series"}, headers)
    if not data or not data.get("data"):
        return None
    result = data["data"][0]
    return {"poster_url": result.get("image_url"), "summary": result.get("overview"), "year": parse_year(result.get("year"))}


def lookup_rawg(client: httpx.Client, api_key: str, title: str) -> dict | None:
    data = _safe_get(client, "https://api.rawg.io/api/games", {"key": api_key, "search": title})
    if not data or not data.get("results"):
        return None
    result = data["results"][0]

    # RAWG's search results carry artwork but no description; that lives only
    # on the per-game endpoint, so the summary costs a second request. A
    # failure there still leaves a usable poster.
    summary = None
    game_id = result.get("id")
    if game_id:
        detail = _safe_get(client, f"https://api.rawg.io/api/games/{game_id}", {"key": api_key})
        if detail:
            summary = detail.get("description_raw") or None

    return {"poster_url": result.get("background_image"), "summary": summary, "year": parse_year(result.get("released"))}


def lookup_steamgriddb(client: httpx.Client, api_key: str, title: str) -> dict | None:
    headers = {"Authorization": f"Bearer {api_key}"}
    search = _safe_get(client, f"https://www.steamgriddb.com/api/v2/search/autocomplete/{title}", {}, headers)
    if not search or not search.get("data"):
        return None
    game_id = search["data"][0]["id"]
    grids = _safe_get(client, f"https://www.steamgriddb.com/api/v2/grids/game/{game_id}", {}, headers)
    if not grids or not grids.get("data"):
        return {"poster_url": None, "summary": None}
    return {"poster_url": grids["data"][0].get("url"), "summary": None}


def lookup_openlibrary(client: httpx.Client, api_key: str | None, title: str) -> dict | None:
    data = _safe_get(client, "https://openlibrary.org/search.json", {"title": title, "limit": 1})
    if not data or not data.get("docs"):
        return None
    doc = data["docs"][0]
    cover_id = doc.get("cover_i")
    return {
        "poster_url": f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg" if cover_id else None,
        "summary": None,
        "year": parse_year(doc.get("first_publish_year")),
    }
