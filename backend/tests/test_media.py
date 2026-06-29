def test_create_and_get_media_item(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    resp = auth_client.post(
        "/api/media",
        json={"title": "The Matrix", "media_type": "movie", "tags": ["scifi", "action"], "collection_id": collection_id},
    )
    assert resp.status_code == 201
    item_id = resp.json()["id"]
    assert resp.json()["source"] == "manual"

    resp = auth_client.get(f"/api/media/{item_id}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "The Matrix"

    collection = auth_client.get("/api/collections").json()[0]
    assert collection["item_count"] == 1


def test_create_media_item_rejects_mismatched_media_type(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    resp = auth_client.post(
        "/api/media",
        json={"title": "A Game", "media_type": "game", "tags": [], "collection_id": collection_id},
    )
    assert resp.status_code == 400


def test_list_filters_by_media_type_and_tag(auth_client, make_collection):
    movies = make_collection("Movies", "movie")
    games = make_collection("Games", "game")
    auth_client.post("/api/media", json={"title": "Movie A", "media_type": "movie", "tags": ["scifi"], "collection_id": movies})
    auth_client.post("/api/media", json={"title": "Game A", "media_type": "game", "tags": ["rpg"], "collection_id": games})

    resp = auth_client.get("/api/media", params={"media_type": "movie"})
    titles = [i["title"] for i in resp.json()]
    assert "Movie A" in titles
    assert "Game A" not in titles

    resp = auth_client.get("/api/media", params={"tag": "rpg"})
    titles = [i["title"] for i in resp.json()]
    assert titles == ["Game A"]


def test_get_missing_item_404(auth_client):
    resp = auth_client.get("/api/media/9999")
    assert resp.status_code == 404


def test_media_requires_auth(client):
    resp = client.get("/api/media")
    assert resp.status_code == 401


def test_patch_stats_marks_not_experienced(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    resp = auth_client.post("/api/media", json={"title": "Y", "media_type": "book", "tags": [], "collection_id": collection_id})
    item_id = resp.json()["id"]

    resp = auth_client.patch(f"/api/media/{item_id}/stats", params={"collection_id": collection_id}, json={"not_experienced": True})
    assert resp.status_code == 200
    assert resp.json()["not_experienced"] is True

    resp = auth_client.patch(f"/api/media/{item_id}/stats", params={"collection_id": collection_id}, json={"not_experienced": False})
    assert resp.json()["not_experienced"] is False


def test_patch_stats_rejects_unowned_collection(auth_client, client, make_collection):
    collection_id = make_collection("Books", "book")
    resp = auth_client.post("/api/media", json={"title": "Y", "media_type": "book", "tags": [], "collection_id": collection_id})
    item_id = resp.json()["id"]

    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    resp = client.patch(f"/api/media/{item_id}/stats", params={"collection_id": collection_id}, json={"not_experienced": True})
    assert resp.status_code == 404
