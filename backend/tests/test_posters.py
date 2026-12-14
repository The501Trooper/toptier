import pytest
import respx
from httpx import Response
from sqlmodel import select

from app import posters
from app.models import MediaItem, PlexConnection, User

JPEG = b"\xff\xd8\xff\xe0fake-jpeg"
TMDB = "https://image.tmdb.org/t/p/w500/dune.jpg"
PLEX = "http://192.168.1.5:32400"


@pytest.fixture(autouse=True)
def public_dns(monkeypatch):
    """Every host resolves to a public address unless a test says otherwise."""
    addresses = {"192.168.1.5": ["192.168.1.5"], "internal.lan": ["10.0.0.7"], "localhost": ["127.0.0.1"]}
    monkeypatch.setattr(posters, "_resolve", lambda host: addresses.get(host, ["93.184.216.34"]))


def _item(session, poster_url, title="Dune"):
    item = MediaItem(title=title, media_type="movie", source="manual", poster_url=poster_url)
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def _user(session, username="tester"):
    return session.exec(select(User).where(User.username == username)).one()


@respx.mock
def test_poster_is_fetched_once_then_served_from_the_cache(auth_client, session, poster_cache_dir):
    item = _item(session, TMDB)
    route = respx.get(TMDB).mock(return_value=Response(200, content=JPEG, headers={"content-type": "image/jpeg"}))

    first = auth_client.get(f"/api/media/{item.id}/poster")
    second = auth_client.get(f"/api/media/{item.id}/poster")

    assert first.status_code == second.status_code == 200
    assert first.content == second.content == JPEG
    assert first.headers["content-type"] == "image/jpeg"
    assert "immutable" in first.headers["cache-control"]
    assert route.call_count == 1
    assert len(list(poster_cache_dir.iterdir())) == 1


def test_api_responses_point_at_the_cache_not_the_source(auth_client, make_collection):
    collection = make_collection("Movies", "movie")
    created = auth_client.post(
        "/api/media",
        json={"title": "Dune", "media_type": "movie", "collection_id": collection, "poster_url": TMDB, "tags": []},
    ).json()

    board = auth_client.get(f"/api/leaderboard?collection_id={collection}").json()

    expected = posters.public_poster_url(created["id"], TMDB)
    assert created["poster_url"] == expected
    assert board["ranked"][0]["poster_url"] == expected
    assert expected.startswith(f"/api/media/{created['id']}/poster?v=")


def test_inline_data_posters_are_passed_through(auth_client, make_collection):
    # A data: URI needs no fetching and carries no token, and the cache can't
    # fetch it anyway, so routing it through the cache only broke the image.
    inline = "data:image/png;base64,iVBORw0KGgo="
    collection = make_collection("Movies", "movie")
    created = auth_client.post(
        "/api/media",
        json={"title": "Dune", "media_type": "movie", "collection_id": collection, "poster_url": inline, "tags": []},
    ).json()

    board = auth_client.get(f"/api/leaderboard?collection_id={collection}").json()

    assert created["poster_url"] == inline
    assert board["ranked"][0]["poster_url"] == inline


@respx.mock
def test_plex_posters_get_the_token_server_side(auth_client, session):
    user = _user(session)
    session.add(PlexConnection(user_id=user.id, server_url=PLEX, token="secret-token"))
    session.commit()
    item = _item(session, f"{PLEX}/library/metadata/1/thumb/170")
    route = respx.get(f"{PLEX}/library/metadata/1/thumb/170").mock(
        return_value=Response(200, content=JPEG, headers={"content-type": "image/jpeg"})
    )

    assert auth_client.get(f"/api/media/{item.id}/poster").status_code == 200
    assert route.calls.last.request.headers["x-plex-token"] == "secret-token"


@respx.mock
def test_the_plex_token_is_never_sent_anywhere_else(auth_client, session):
    user = _user(session)
    session.add(PlexConnection(user_id=user.id, server_url=PLEX, token="secret-token"))
    session.commit()
    item = _item(session, TMDB)
    route = respx.get(TMDB).mock(return_value=Response(200, content=JPEG, headers={"content-type": "image/jpeg"}))

    auth_client.get(f"/api/media/{item.id}/poster")

    assert "x-plex-token" not in route.calls.last.request.headers


@pytest.mark.parametrize(
    "url",
    ["http://localhost/admin.png", "http://internal.lan/x.jpg", "http://192.168.1.5:32400/thumb", "file:///etc/passwd"],
)
@respx.mock(assert_all_called=False)
def test_private_addresses_are_refused(auth_client, session, url):
    """Any account can set a poster URL, so the server must not fetch its own
    network on their behalf; only the user's own Plex server is trusted."""
    item = _item(session, url)

    assert auth_client.get(f"/api/media/{item.id}/poster").status_code == 404
    assert respx.calls.call_count == 0


@respx.mock
def test_a_redirect_into_the_private_network_is_refused(auth_client, session):
    item = _item(session, "https://covers.example/b/id/1-L.jpg")
    respx.get("https://covers.example/b/id/1-L.jpg").mock(
        return_value=Response(302, headers={"location": "http://internal.lan/secret.jpg"})
    )
    inner = respx.get("http://internal.lan/secret.jpg").mock(return_value=Response(200, content=JPEG))

    assert auth_client.get(f"/api/media/{item.id}/poster").status_code == 404
    assert not inner.called


@respx.mock
def test_a_public_redirect_is_followed(auth_client, session):
    item = _item(session, "https://covers.example/b/id/1-L.jpg")
    respx.get("https://covers.example/b/id/1-L.jpg").mock(
        return_value=Response(302, headers={"location": "https://archive.example/1.jpg"})
    )
    respx.get("https://archive.example/1.jpg").mock(
        return_value=Response(200, content=JPEG, headers={"content-type": "image/jpeg"})
    )

    assert auth_client.get(f"/api/media/{item.id}/poster").content == JPEG


@respx.mock
def test_a_non_image_response_is_not_cached(auth_client, session, poster_cache_dir):
    item = _item(session, TMDB)
    respx.get(TMDB).mock(return_value=Response(200, content=b"<html>", headers={"content-type": "text/html"}))

    assert auth_client.get(f"/api/media/{item.id}/poster").status_code == 404
    assert list(poster_cache_dir.iterdir()) == []


def test_posters_require_auth(client):
    assert client.get("/api/media/1/poster").status_code == 401


def test_strip_plex_token_keeps_the_rest_of_the_url():
    assert posters.strip_plex_token(f"{PLEX}/thumb/1?X-Plex-Token=abc&width=300") == f"{PLEX}/thumb/1?width=300"
    assert posters.strip_plex_token(TMDB) == TMDB


def test_cache_stats_prune_and_clear(auth_client, session, poster_cache_dir):
    kept = _item(session, TMDB, "Kept")
    changed = _item(session, "https://image.example/new.jpg", "Changed")
    posters.store(kept.id, TMDB, JPEG, "image/jpeg")
    posters.store(changed.id, "https://image.example/old.jpg", JPEG, "image/jpeg")
    posters.store(9999, "https://image.example/gone.jpg", JPEG, "image/jpeg")
    (poster_cache_dir / ".incoming-abc").write_bytes(b"half")

    stats = auth_client.get("/api/maintenance/poster-cache").json()
    assert stats == {"files": 4, "bytes": 3 * len(JPEG) + 4}

    pruned = auth_client.post("/api/maintenance/poster-cache/prune").json()
    assert pruned == {"removed": 3, "bytes_freed": 2 * len(JPEG) + 4}
    assert posters.find_cached(kept.id, TMDB) is not None

    cleared = auth_client.post("/api/maintenance/poster-cache/clear").json()
    assert cleared == {"removed": 1, "bytes_freed": len(JPEG)}
    assert list(poster_cache_dir.iterdir()) == []


def test_deleting_a_collection_removes_the_posters_only_it_used(auth_client, make_collection, session):
    collection = make_collection("Movies", "movie")
    item_id = auth_client.post(
        "/api/media",
        json={"title": "Dune", "media_type": "movie", "collection_id": collection, "poster_url": TMDB, "tags": []},
    ).json()["id"]
    posters.store(item_id, TMDB, JPEG, "image/jpeg")

    auth_client.delete(f"/api/collections/{collection}")

    assert posters.find_cached(item_id, TMDB) is None
