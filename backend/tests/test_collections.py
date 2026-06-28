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
