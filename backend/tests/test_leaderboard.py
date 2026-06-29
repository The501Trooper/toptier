def test_leaderboard_ranks_all_at_default_rating(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    for title in ["Low", "Mid", "High"]:
        auth_client.post("/api/media", json={"title": title, "media_type": "movie", "tags": [], "collection_id": collection_id})

    body = auth_client.get("/api/leaderboard", params={"collection_id": collection_id}).json()
    assert {e["title"] for e in body["ranked"]} == {"Low", "Mid", "High"}
    assert all(e["tier"] == "B" for e in body["ranked"])  # default 1500 falls in B band
    assert body["not_experienced"] == []


def test_leaderboard_separates_not_experienced(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    resp = auth_client.post("/api/media", json={"title": "Unseen", "media_type": "book", "tags": [], "collection_id": collection_id})
    item_id = resp.json()["id"]
    auth_client.patch(f"/api/media/{item_id}/stats", params={"collection_id": collection_id}, json={"not_experienced": True})

    body = auth_client.get("/api/leaderboard", params={"collection_id": collection_id}).json()
    assert body["ranked"] == []
    assert [e["title"] for e in body["not_experienced"]] == ["Unseen"]


def test_leaderboard_rejects_unowned_collection(auth_client, client, make_collection):
    collection_id = make_collection("Movies", "movie")
    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    resp = client.get("/api/leaderboard", params={"collection_id": collection_id})
    assert resp.status_code == 404
