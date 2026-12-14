"""Posters, fetched once and kept on the server.

The browser never loads a poster from its source. It asks the API, which
serves a cached copy or fetches one first. That keeps posters working when a
source goes away, and keeps credentials off the page: a Plex poster needs the
Plex token, which is added here, server-side, and never stored in the URL.

Cached files are named "<media item id>-<hash of its poster url>.<ext>", so
a title whose poster changes gets a new file and the old one is recognisably
stale: that is what pruning removes.
"""

import hashlib
import ipaddress
import os
import socket
import tempfile
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import httpx

from app.config import get_settings

MAX_POSTER_BYTES = 10 * 1024 * 1024
MAX_REDIRECTS = 3
FETCH_TIMEOUT = 10.0

EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/avif": "avif",
}
MEDIA_TYPES = {ext: media_type for media_type, ext in EXTENSIONS.items()}


class PosterUnavailableError(Exception):
    pass


def cache_dir() -> Path:
    path = Path(get_settings().poster_cache_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def url_hash(poster_url: str) -> str:
    return hashlib.sha256(poster_url.encode()).hexdigest()[:16]


def public_poster_url(media_item_id: int, poster_url: str | None) -> str | None:
    """What the browser is given in place of the source URL. The hash makes
    each version of a poster its own URL, so the browser may cache it forever."""
    if not poster_url:
        return None
    if poster_url.startswith("data:"):
        # Inline images need no fetching and carry no token; the cache can only
        # fetch http(s), so routing these through it would just break them.
        return poster_url
    return f"/api/media/{media_item_id}/poster?v={url_hash(poster_url)[:8]}"


def strip_plex_token(url: str | None) -> str | None:
    """Plex poster URLs used to carry the token as a query parameter."""
    if not url or "x-plex-token" not in url.lower():
        return url
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() != "x-plex-token"]
    return urlunsplit(parts._replace(query=urlencode(query)))


def find_cached(media_item_id: int, poster_url: str) -> Path | None:
    prefix = f"{media_item_id}-{url_hash(poster_url)}."
    for path in cache_dir().glob(f"{media_item_id}-*"):
        if path.name.startswith(prefix):
            return path
    return None


def media_type_for(path: Path) -> str:
    return MEDIA_TYPES.get(path.suffix.lstrip("."), "application/octet-stream")


def _resolve(host: str) -> list[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, None)]


def _check_destination(url: str, trusted_origin: str | None) -> None:
    """Refuse anything but a public http(s) address.

    Any account can give a title a poster URL, and this server fetches it, so
    an unchecked URL would let anyone make the server request addresses on its
    own network. The user's own Plex server is the one private address that is
    expected, and is allowed.
    """
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise PosterUnavailableError("Unsupported poster address")
    if trusted_origin and _origin(url) == trusted_origin:
        return
    try:
        addresses = _resolve(parts.hostname)
    except OSError as exc:
        raise PosterUnavailableError("Poster host could not be found") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%")[0])
        if not ip.is_global:
            raise PosterUnavailableError("Poster address is not public")


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}".lower()


def fetch_poster(url: str, plex_server_url: str | None = None, plex_token: str | None = None) -> tuple[bytes, str]:
    """Download an image, following a few redirects, each checked in turn."""
    plex_origin = _origin(plex_server_url) if plex_server_url else None
    with httpx.Client(timeout=FETCH_TIMEOUT, follow_redirects=False) as client:
        for _ in range(MAX_REDIRECTS + 1):
            _check_destination(url, plex_origin)
            headers = {"X-Plex-Token": plex_token} if plex_token and _origin(url) == plex_origin else {}
            try:
                with client.stream("GET", url, headers=headers) as resp:
                    if resp.is_redirect:
                        url = urljoin(url, resp.headers.get("location", ""))
                        continue
                    if resp.status_code != 200:
                        raise PosterUnavailableError(f"Poster source answered {resp.status_code}")
                    media_type = resp.headers.get("content-type", "").split(";")[0].strip().lower()
                    if media_type not in EXTENSIONS:
                        raise PosterUnavailableError("Poster source did not return an image")
                    body = bytearray()
                    for chunk in resp.iter_bytes():
                        body.extend(chunk)
                        if len(body) > MAX_POSTER_BYTES:
                            raise PosterUnavailableError("Poster is too large")
                    return bytes(body), media_type
            except httpx.HTTPError as exc:
                raise PosterUnavailableError("Poster source could not be reached") from exc
    raise PosterUnavailableError("Too many redirects")


def store(media_item_id: int, poster_url: str, body: bytes, media_type: str) -> Path:
    directory = cache_dir()
    target = directory / f"{media_item_id}-{url_hash(poster_url)}.{EXTENSIONS[media_type]}"
    # Written aside and moved into place, so a request racing this one never
    # serves a half-written file.
    fd, temp = tempfile.mkstemp(dir=directory, prefix=".incoming-")
    with os.fdopen(fd, "wb") as handle:
        handle.write(body)
    os.replace(temp, target)
    return target


def remove_for_item(media_item_id: int) -> None:
    for path in cache_dir().glob(f"{media_item_id}-*"):
        path.unlink(missing_ok=True)


def _cached_files() -> list[Path]:
    return [p for p in cache_dir().iterdir() if p.is_file()]


def cache_stats() -> dict:
    files = _cached_files()
    return {"files": len(files), "bytes": sum(p.stat().st_size for p in files)}


def _remove(paths: list[Path]) -> dict:
    freed = 0
    for path in paths:
        freed += path.stat().st_size
        path.unlink(missing_ok=True)
    return {"removed": len(paths), "bytes_freed": freed}


def clear_cache() -> dict:
    return _remove(_cached_files())


def prune_cache(current: dict[int, str | None]) -> dict:
    """Remove files no title uses any more: the title is gone, its poster has
    changed since, or the file was left half-written. `current` maps each
    media item id to its poster URL."""
    stale = []
    for path in _cached_files():
        stem = path.name.split(".", 1)[0]
        item_id, _, digest = stem.partition("-")
        poster_url = current.get(int(item_id)) if item_id.isdigit() else None
        if not poster_url or digest != url_hash(poster_url):
            stale.append(path)
    return _remove(stale)
