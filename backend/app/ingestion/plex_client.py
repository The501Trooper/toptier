import httpx

PLEX_SECTION_TYPES = {"movie", "show"}


def _headers(token: str) -> dict:
    return {"X-Plex-Token": token, "Accept": "application/json"}


def verify_connection(client: httpx.Client, server_url: str, token: str) -> bool:
    try:
        resp = client.get(f"{server_url}/identity", headers=_headers(token), timeout=5.0)
        resp.raise_for_status()
        return True
    except Exception:
        return False


def list_sections(client: httpx.Client, server_url: str, token: str) -> list[dict]:
    resp = client.get(f"{server_url}/library/sections", headers=_headers(token), timeout=5.0)
    resp.raise_for_status()
    directories = resp.json().get("MediaContainer", {}).get("Directory", [])
    return [
        {"key": d["key"], "title": d["title"], "type": d["type"]}
        for d in directories
        if d.get("type") in PLEX_SECTION_TYPES
    ]


def fetch_section_items(client: httpx.Client, server_url: str, token: str, section_key: str) -> list[dict]:
    resp = client.get(f"{server_url}/library/sections/{section_key}/all", headers=_headers(token), timeout=5.0)
    resp.raise_for_status()
    items = resp.json().get("MediaContainer", {}).get("Metadata", [])

    # The token is deliberately left out: a poster URL is stored, backed up
    # and was once sent to the browser. The poster cache adds it when it
    # fetches from this server.
    resolved = []
    for item in items:
        item = dict(item)
        thumb = item.get("thumb")
        item["thumb"] = f"{server_url}{thumb}" if thumb else None
        resolved.append(item)
    return resolved
