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
    first = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()
    second = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()
    assert {i["id"] for i in first["items"]} == {i["id"] for i in second["items"]}


def test_submit_winner_updates_elo_and_advances(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    ids = _add_items(auth_client, collection_id, 3)
    pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    winner_id, loser_id = pair[0]["id"], pair[1]["id"]
    third_id = next(i for i in ids if i not in (winner_id, loser_id))

    resp = auth_client.post(
        "/api/matchup/result",
        params={"collection_id": collection_id},
        json={"result": "winner", "winner_id": winner_id, "loser_id": loser_id},
    )
    assert resp.status_code == 200

    next_pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    assert third_id in {i["id"] for i in next_pair}


def test_not_experienced_excludes_item_from_future_pairs(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    ids = _add_items(auth_client, collection_id, 3)
    pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    flagged_id = pair[0]["id"]

    resp = auth_client.post(
        "/api/matchup/result", params={"collection_id": collection_id}, json={"result": "not_experienced", "item_id": flagged_id}
    )
    assert resp.status_code == 200

    for _ in range(5):
        next_pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
        assert flagged_id not in {i["id"] for i in next_pair}
        auth_client.post(
            "/api/matchup/result",
            params={"collection_id": collection_id},
            json={"result": "winner", "winner_id": next_pair[0]["id"], "loser_id": next_pair[1]["id"]},
        )


def test_matchup_404_when_not_enough_items(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    resp = auth_client.get("/api/matchup", params={"collection_id": collection_id})
    assert resp.status_code == 404


def test_matchup_rejects_unowned_collection(auth_client, client, make_collection):
    collection_id = make_collection("Movies", "movie")
    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    resp = client.get("/api/matchup", params={"collection_id": collection_id})
    assert resp.status_code == 404


def test_two_collections_rank_the_same_item_independently(auth_client, make_collection):
    small = make_collection("Small List", "movie")
    big = make_collection("All Movies", "movie")
    _add_items(auth_client, small, 3)
    _add_items(auth_client, big, 3)

    pair = auth_client.get("/api/matchup", params={"collection_id": small}).json()["items"]
    auth_client.post(
        "/api/matchup/result",
        params={"collection_id": small},
        json={"result": "winner", "winner_id": pair[0]["id"], "loser_id": pair[1]["id"]},
    )

    small_board = auth_client.get("/api/leaderboard", params={"collection_id": small}).json()
    big_board = auth_client.get("/api/leaderboard", params={"collection_id": big}).json()
    small_ratings = {e["title"]: e["elo_rating"] for e in small_board["ranked"]}
    big_ratings = {e["title"]: e["elo_rating"] for e in big_board["ranked"]}
    assert any(small_ratings[t] != 1500.0 for t in small_ratings)
    assert all(r == 1500.0 for r in big_ratings.values())


def _stats(auth_client, collection_id):
    board = auth_client.get("/api/leaderboard", params={"collection_id": collection_id}).json()
    entries = board["ranked"] + board["not_experienced"]
    return {e["id"]: (e["elo_rating"], e["match_count"]) for e in entries}, {e["id"] for e in board["not_experienced"]}


def test_undo_reverts_a_winner_and_restores_the_pair(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    _add_items(auth_client, collection_id, 4)
    before = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()
    assert before["can_undo"] is False
    stats_before, _ = _stats(auth_client, collection_id)
    pair = before["items"]

    auth_client.post(
        "/api/matchup/result",
        params={"collection_id": collection_id},
        json={"result": "winner", "winner_id": pair[0]["id"], "loser_id": pair[1]["id"]},
    )
    assert auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["can_undo"] is True

    resp = auth_client.post("/api/matchup/undo", params={"collection_id": collection_id})
    assert resp.status_code == 200

    after = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()
    assert [i["id"] for i in after["items"]] == [i["id"] for i in pair]
    assert after["can_undo"] is False
    stats_after, _ = _stats(auth_client, collection_id)
    assert stats_after == stats_before


def test_undo_reverts_a_not_experienced_mark(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    _add_items(auth_client, collection_id, 4)
    pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    flagged_id = pair[1]["id"]

    auth_client.post(
        "/api/matchup/result",
        params={"collection_id": collection_id},
        json={"result": "not_experienced", "item_id": flagged_id},
    )
    _, skipped = _stats(auth_client, collection_id)
    assert flagged_id in skipped

    auth_client.post("/api/matchup/undo", params={"collection_id": collection_id})

    _, skipped = _stats(auth_client, collection_id)
    assert flagged_id not in skipped
    after = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    assert [i["id"] for i in after] == [i["id"] for i in pair]


def test_undo_only_remembers_one_result(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    _add_items(auth_client, collection_id, 4)
    for _ in range(2):
        pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
        auth_client.post(
            "/api/matchup/result",
            params={"collection_id": collection_id},
            json={"result": "winner", "winner_id": pair[0]["id"], "loser_id": pair[1]["id"]},
        )

    assert auth_client.post("/api/matchup/undo", params={"collection_id": collection_id}).status_code == 200
    assert auth_client.post("/api/matchup/undo", params={"collection_id": collection_id}).status_code == 409


def test_undo_with_nothing_to_undo_is_a_conflict(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    _add_items(auth_client, collection_id, 3)
    resp = auth_client.post("/api/matchup/undo", params={"collection_id": collection_id})
    assert resp.status_code == 409


def test_changing_the_tag_filter_forgets_the_undo(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    _add_items(auth_client, collection_id, 4)
    pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    auth_client.post(
        "/api/matchup/result",
        params={"collection_id": collection_id},
        json={"result": "winner", "winner_id": pair[0]["id"], "loser_id": pair[1]["id"]},
    )
    # The remembered pair belongs to the old filter; restoring it under a new
    # one would show titles the filter excludes.
    auth_client.get("/api/matchup", params={"collection_id": collection_id, "tag": "scifi"})
    resp = auth_client.post("/api/matchup/undo", params={"collection_id": collection_id})
    assert resp.status_code == 409


def test_a_concurrent_first_request_reuses_the_session_it_lost_the_race_to(session, auth_client, make_collection):
    # Two tabs (or two e2e workers) opening the matchup at once both see no
    # session and both insert one; the unique constraint rejects the second.
    # That request must pick up the winner's row, not fail with a 500.
    from sqlmodel import select

    from app.models import ActiveSession, User
    from app.routers.matchup import _get_or_create_session

    collection_id = make_collection("Movies", "movie")
    user = session.exec(select(User)).first()
    winner = ActiveSession(user_id=user.id, collection_id=collection_id)
    session.add(winner)
    session.commit()

    real_exec = session.exec
    calls = {"n": 0}

    class _Missed:
        def first(self):
            return None

    def exec_that_misses_once(statement, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return _Missed()  # the lookup ran just before the other insert landed
        return real_exec(statement, *args, **kwargs)

    session.exec = exec_that_misses_once
    try:
        active = _get_or_create_session(session, user.id, collection_id)
    finally:
        session.exec = real_exec

    assert active.id == winner.id
    rows = session.exec(
        select(ActiveSession).where(ActiveSession.user_id == user.id, ActiveSession.collection_id == collection_id)
    ).all()
    assert len(rows) == 1
