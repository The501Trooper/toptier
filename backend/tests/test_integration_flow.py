def test_full_flow_register_to_export(client):
    """
    End-to-end integration test: register → login → add media → pair → rank → export
    """
    # Step 1: Register and login
    resp = client.post("/api/auth/register", json={"username": "flow", "password": "secret123"})
    assert resp.status_code == 201

    resp = client.post("/api/auth/login", json={"username": "flow", "password": "secret123"})
    assert resp.status_code == 200

    # Step 2: Add three media items
    resp = client.post("/api/collections", json={"name": "Books", "media_type": "book"})
    collection_id = resp.json()["id"]
    for title in ["A", "B", "C"]:
        resp = client.post(
            "/api/media",
            json={"title": title, "media_type": "book", "tags": ["fiction"], "collection_id": collection_id},
        )
        assert resp.status_code == 201

    # Step 3: Get a matchup pair
    pair = client.get("/api/matchup").json()["items"]
    assert len(pair) == 2

    # Step 4: Submit a winner result
    resp = client.post(
        "/api/matchup/result",
        json={"result": "winner", "winner_id": pair[0]["id"], "loser_id": pair[1]["id"]},
    )
    assert resp.status_code == 200

    # Step 5: Get the leaderboard
    board = client.get("/api/leaderboard").json()
    assert len(board["ranked"]) == 3

    # Step 6: Export as JSON
    export_resp = client.get("/api/export", params={"format": "json"})
    assert export_resp.status_code == 200
    assert len(export_resp.json()) == 3
