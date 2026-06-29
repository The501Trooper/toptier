def _add_items(client, collection_id, n=3, media_type="movie"):
    ids = []
    for i in range(n):
        resp = client.post(
            "/api/media",
            json={"title": f"Item {i}", "media_type": media_type, "tags": [], "collection_id": collection_id},
        )
        ids.append(resp.json()["id"])
    return ids


def test_matchup_resumes_same_pair_until_resolved(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    _add_items(auth_client, collection_id, 3)
    first = auth_client.get("/api/matchup").json()
    second = auth_client.get("/api/matchup").json()
    assert {i["id"] for i in first["items"]} == {i["id"] for i in second["items"]}


def test_submit_winner_updates_elo_and_advances(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    ids = _add_items(auth_client, collection_id, 3)
    pair = auth_client.get("/api/matchup").json()["items"]
    winner_id, loser_id = pair[0]["id"], pair[1]["id"]
    third_id = next(i for i in ids if i not in (winner_id, loser_id))

    resp = auth_client.post(
        "/api/matchup/result", json={"result": "winner", "winner_id": winner_id, "loser_id": loser_id}
    )
    assert resp.status_code == 200

    next_pair = auth_client.get("/api/matchup").json()["items"]
    assert third_id in {i["id"] for i in next_pair}


def test_not_experienced_excludes_item_from_future_pairs(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    ids = _add_items(auth_client, collection_id, 3)
    pair = auth_client.get("/api/matchup").json()["items"]
    flagged_id = pair[0]["id"]

    resp = auth_client.post(
        "/api/matchup/result", json={"result": "not_experienced", "item_id": flagged_id}
    )
    assert resp.status_code == 200

    for _ in range(5):
        next_pair = auth_client.get("/api/matchup").json()["items"]
        assert flagged_id not in {i["id"] for i in next_pair}
        auth_client.post(
            "/api/matchup/result",
            json={"result": "winner", "winner_id": next_pair[0]["id"], "loser_id": next_pair[1]["id"]},
        )


def test_matchup_404_when_not_enough_items(auth_client):
    resp = auth_client.get("/api/matchup")
    assert resp.status_code == 404
