def test_leaderboard_ranks_all_at_default_rating(auth_client):
    for title in ["Low", "Mid", "High"]:
        auth_client.post("/api/media", json={"title": title, "media_type": "movie", "tags": []})

    body = auth_client.get("/api/leaderboard").json()
    assert {e["title"] for e in body["ranked"]} == {"Low", "Mid", "High"}
    assert all(e["tier"] == "B" for e in body["ranked"])  # default 1500 falls in B band
    assert body["not_experienced"] == []


def test_leaderboard_separates_not_experienced(auth_client):
    resp = auth_client.post("/api/media", json={"title": "Unseen", "media_type": "book", "tags": []})
    item_id = resp.json()["id"]
    auth_client.patch(f"/api/media/{item_id}/stats", json={"not_experienced": True})

    body = auth_client.get("/api/leaderboard").json()
    assert body["ranked"] == []
    assert [e["title"] for e in body["not_experienced"]] == ["Unseen"]
