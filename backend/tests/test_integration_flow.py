def test_full_flow_register_to_export(client):
    resp = client.post("/api/auth/register", json={"username": "flow", "password": "secret123"})
    assert resp.status_code == 201

    resp = client.post("/api/auth/login", json={"username": "flow", "password": "secret123"})
    assert resp.status_code == 200

    collection_id = client.post("/api/collections", json={"name": "Books", "media_type": "book"}).json()["id"]

    for title in ["A", "B", "C"]:
        resp = client.post(
            "/api/media", json={"title": title, "media_type": "book", "tags": ["fiction"], "collection_id": collection_id}
        )
        assert resp.status_code == 201

    pair = client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    assert len(pair) == 2

    resp = client.post(
        "/api/matchup/result",
        params={"collection_id": collection_id},
        json={"result": "winner", "winner_id": pair[0]["id"], "loser_id": pair[1]["id"]},
    )
    assert resp.status_code == 200

    board = client.get("/api/leaderboard", params={"collection_id": collection_id}).json()
    assert len(board["ranked"]) == 3

    export_resp = client.get("/api/export", params={"format": "json", "collection_id": collection_id})
    assert export_resp.status_code == 200
    assert len(export_resp.json()) == 3
