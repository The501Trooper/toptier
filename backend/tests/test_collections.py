def test_create_and_list_collections(auth_client):
    resp = auth_client.post("/api/collections", json={"name": "Movies", "media_type": "movie"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Movies"
    assert body["media_type"] == "movie"
    assert body["item_count"] == 0

    resp = auth_client.get("/api/collections")
    assert resp.status_code == 200
    assert [c["name"] for c in resp.json()] == ["Movies"]


def test_rename_collection(auth_client):
    created = auth_client.post("/api/collections", json={"name": "Movies", "media_type": "movie"}).json()
    resp = auth_client.patch(f"/api/collections/{created['id']}", json={"name": "Top Movies"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Top Movies"


def test_delete_collection(auth_client):
    created = auth_client.post("/api/collections", json={"name": "Movies", "media_type": "movie"}).json()
    resp = auth_client.delete(f"/api/collections/{created['id']}")
    assert resp.status_code == 204
    assert auth_client.get("/api/collections").json() == []


def test_cannot_access_another_users_collection(auth_client, client):
    created = auth_client.post("/api/collections", json={"name": "Movies", "media_type": "movie"}).json()

    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    resp = client.patch(f"/api/collections/{created['id']}", json={"name": "Hijacked"})
    assert resp.status_code == 404


def test_collections_require_auth(client):
    resp = client.get("/api/collections")
    assert resp.status_code == 401


def test_delete_collection_reclaims_its_media_and_session(auth_client, session):
    """Deleting a collection must not leave rows behind that nothing can reach.

    MediaItem rows are keyed independently of collections, so deleting a
    collection used to strand every item it owned: reachable by no query the
    app makes, but still counting against the table forever.
    """
    from sqlmodel import select

    from app.models import ActiveSession, CollectionItem, MediaItem

    collection_id = auth_client.post(
        "/api/collections", json={"name": "Movies", "media_type": "movie"}
    ).json()["id"]

    for title in ("Dune", "Arrival"):
        auth_client.post(
            "/api/media",
            json={"title": title, "media_type": "movie", "collection_id": collection_id, "tags": []},
        )

    # Requesting a matchup is what creates the ActiveSession row.
    auth_client.get(f"/api/matchup?collection_id={collection_id}")

    assert len(session.exec(select(MediaItem)).all()) == 2
    assert len(session.exec(select(ActiveSession)).all()) == 1

    assert auth_client.delete(f"/api/collections/{collection_id}").status_code == 204

    assert session.exec(select(MediaItem)).all() == []
    assert session.exec(select(CollectionItem)).all() == []
    assert session.exec(select(ActiveSession)).all() == []


def test_delete_collection_keeps_media_shared_with_another_collection(auth_client, session):
    """An item still held by a surviving collection is not reclaimed.

    There is no HTTP route for adding an existing item to a second collection,
    so the link is made directly — the sharing it represents is real, and
    reclamation must respect it.
    """
    from sqlmodel import select

    from app.collection_items import get_or_create_collection_item
    from app.models import MediaItem

    keep_id = auth_client.post(
        "/api/collections", json={"name": "Keep", "media_type": "movie"}
    ).json()["id"]
    drop_id = auth_client.post(
        "/api/collections", json={"name": "Drop", "media_type": "movie"}
    ).json()["id"]

    item_id = auth_client.post(
        "/api/media",
        json={"title": "Dune", "media_type": "movie", "collection_id": drop_id, "tags": []},
    ).json()["id"]
    get_or_create_collection_item(session, keep_id, item_id)

    assert auth_client.delete(f"/api/collections/{drop_id}").status_code == 204

    remaining = session.exec(select(MediaItem)).all()
    assert [m.title for m in remaining] == ["Dune"]


def test_collection_tags_lists_distinct_tags_in_use(auth_client):
    """The tag filter is free text, so the UI needs the tags actually present."""
    collection_id = auth_client.post(
        "/api/collections", json={"name": "Movies", "media_type": "movie"}
    ).json()["id"]

    for title, tags in (("Dune", ["scifi", "epic"]), ("Arrival", ["scifi"]), ("Heat", ["crime"])):
        auth_client.post(
            "/api/media",
            json={"title": title, "media_type": "movie", "collection_id": collection_id, "tags": tags},
        )

    resp = auth_client.get(f"/api/collections/{collection_id}/tags")
    assert resp.status_code == 200
    # Sorted and de-duplicated: "scifi" appears on two items but once here.
    assert resp.json() == ["crime", "epic", "scifi"]


def test_collection_tags_is_scoped_to_the_collection(auth_client):
    movies = auth_client.post(
        "/api/collections", json={"name": "Movies", "media_type": "movie"}
    ).json()["id"]
    games = auth_client.post(
        "/api/collections", json={"name": "Games", "media_type": "game"}
    ).json()["id"]

    auth_client.post(
        "/api/media",
        json={"title": "Dune", "media_type": "movie", "collection_id": movies, "tags": ["scifi"]},
    )
    auth_client.post(
        "/api/media",
        json={"title": "Doom", "media_type": "game", "collection_id": games, "tags": ["shooter"]},
    )

    assert auth_client.get(f"/api/collections/{movies}/tags").json() == ["scifi"]
    assert auth_client.get(f"/api/collections/{games}/tags").json() == ["shooter"]


def test_collection_tags_returns_empty_for_an_untagged_collection(auth_client):
    collection_id = auth_client.post(
        "/api/collections", json={"name": "Movies", "media_type": "movie"}
    ).json()["id"]
    auth_client.post(
        "/api/media",
        json={"title": "Dune", "media_type": "movie", "collection_id": collection_id, "tags": []},
    )

    assert auth_client.get(f"/api/collections/{collection_id}/tags").json() == []


def test_collection_tags_requires_ownership(auth_client, client):
    collection_id = auth_client.post(
        "/api/collections", json={"name": "Movies", "media_type": "movie"}
    ).json()["id"]

    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    assert client.get(f"/api/collections/{collection_id}/tags").status_code == 404
