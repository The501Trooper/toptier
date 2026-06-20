def test_create_and_get_media_item(auth_client):
    resp = auth_client.post(
        "/api/media", json={"title": "The Matrix", "media_type": "movie", "tags": ["scifi", "action"]}
    )
    assert resp.status_code == 201
    item_id = resp.json()["id"]
    assert resp.json()["source"] == "manual"

    resp = auth_client.get(f"/api/media/{item_id}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "The Matrix"


def test_list_filters_by_media_type_and_tag(auth_client):
    auth_client.post("/api/media", json={"title": "Movie A", "media_type": "movie", "tags": ["scifi"]})
    auth_client.post("/api/media", json={"title": "Game A", "media_type": "game", "tags": ["rpg"]})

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
