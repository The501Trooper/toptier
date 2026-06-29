def test_leaderboard_ranks_all_at_default_rating(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    for title in ["Low", "Mid", "High"]:
        auth_client.post(
            "/api/media", json={"title": title, "media_type": "movie", "tags": [], "collection_id": collection_id}
        )

    body = auth_client.get("/api/leaderboard").json()
    assert {e["title"] for e in body["ranked"]} == {"Low", "Mid", "High"}
    assert all(e["tier"] == "B" for e in body["ranked"])  # default 1500 falls in B band
    assert body["not_experienced"] == []


def test_leaderboard_separates_not_experienced(auth_client, make_collection, session):
    # NOTE: app/leaderboard.py still reads legacy per-user UserMediaStats (app.stats),
    # not the new CollectionItem ratings; collection-scoping the leaderboard is Task 9.
    # So this test sets not_experienced via the legacy stats helper directly, matching
    # what the leaderboard endpoint currently consults.
    from app.stats import get_or_create_stats

    collection_id = make_collection("Books", "book")
    resp = auth_client.post(
        "/api/media", json={"title": "Unseen", "media_type": "book", "tags": [], "collection_id": collection_id}
    )
    item_id = resp.json()["id"]
    stats = get_or_create_stats(session, 1, item_id)
    stats.not_experienced = True
    session.add(stats)
    session.commit()

    body = auth_client.get("/api/leaderboard").json()
    assert body["ranked"] == []
    assert [e["title"] for e in body["not_experienced"]] == ["Unseen"]
