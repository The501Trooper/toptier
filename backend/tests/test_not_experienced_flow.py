"""Marking an item as not-experienced should replace only that item."""

from sqlmodel import select

from app.models import ActiveSession, CollectionItem


def _active_pair(session, collection_id):
    session.expire_all()
    active = session.exec(
        select(ActiveSession).where(ActiveSession.collection_id == collection_id)
    ).first()
    return list(active.current_pair_item_ids or [])


def _seed(auth_client, make_collection, titles):
    collection_id = make_collection("Movies", "movie")
    ids = {}
    for title in titles:
        resp = auth_client.post(
            "/api/media",
            json={"title": title, "media_type": "movie", "collection_id": collection_id, "tags": []},
        )
        ids[title] = resp.json()["id"]
    return collection_id, ids


def _pair(auth_client, collection_id):
    resp = auth_client.get(f"/api/matchup?collection_id={collection_id}")
    return [item["id"] for item in resp.json()["items"]]


def test_marking_the_second_item_keeps_the_first(auth_client, make_collection, session):
    collection_id, _ = _seed(auth_client, make_collection, ["A", "B", "C", "D", "E"])
    first, second = _pair(auth_client, collection_id)

    auth_client.post(
        f"/api/matchup/result?collection_id={collection_id}",
        json={"result": "not_experienced", "item_id": second},
    )

    # Asserted on the stored pair rather than on a refetch: discarding the
    # whole pair and re-selecting can coincidentally return the survivor, so a
    # behavioural check here passes at random against the very bug it targets.
    stored = _active_pair(session, collection_id)
    assert stored[0] == first, "the survivor must stay, in its original slot"
    assert stored[1] != second

    new_first, new_second = _pair(auth_client, collection_id)
    assert new_first == first
    assert new_second != second


def test_marking_the_first_item_keeps_the_second_in_place(auth_client, make_collection, session):
    collection_id, _ = _seed(auth_client, make_collection, ["A", "B", "C", "D", "E"])
    first, second = _pair(auth_client, collection_id)

    auth_client.post(
        f"/api/matchup/result?collection_id={collection_id}",
        json={"result": "not_experienced", "item_id": first},
    )

    stored = _active_pair(session, collection_id)
    assert stored[1] == second, "the survivor must stay, in its original slot"
    assert stored[0] != first


def test_the_rejected_item_does_not_come_back(auth_client, make_collection):
    collection_id, _ = _seed(auth_client, make_collection, ["A", "B", "C", "D", "E"])
    _, second = _pair(auth_client, collection_id)

    auth_client.post(
        f"/api/matchup/result?collection_id={collection_id}",
        json={"result": "not_experienced", "item_id": second},
    )

    for _ in range(5):
        assert second not in _pair(auth_client, collection_id)


def test_choosing_a_winner_still_clears_the_whole_pair(auth_client, make_collection, session):
    collection_id, _ = _seed(auth_client, make_collection, ["A", "B", "C", "D", "E"])
    first, second = _pair(auth_client, collection_id)

    auth_client.post(
        f"/api/matchup/result?collection_id={collection_id}",
        json={"result": "winner", "winner_id": first, "loser_id": second},
    )

    # A completed comparison is done with both items, unlike a rejection.
    assert _active_pair(session, collection_id) == []


def test_running_out_of_opponents_is_reported_rather_than_crashing(auth_client, make_collection):
    collection_id, _ = _seed(auth_client, make_collection, ["A", "B"])
    _, second = _pair(auth_client, collection_id)

    auth_client.post(
        f"/api/matchup/result?collection_id={collection_id}",
        json={"result": "not_experienced", "item_id": second},
    )

    # One survivor and nothing to pair it with.
    assert auth_client.get(f"/api/matchup?collection_id={collection_id}").status_code == 404


def test_reset_clears_every_not_experienced_item_in_the_collection(auth_client, make_collection, session):
    collection_id, ids = _seed(auth_client, make_collection, ["A", "B", "C", "D"])
    for title in ("A", "B"):
        auth_client.patch(
            f"/api/media/{ids[title]}/stats?collection_id={collection_id}",
            json={"not_experienced": True},
        )

    resp = auth_client.post(f"/api/collections/{collection_id}/not-experienced/reset")

    assert resp.status_code == 200
    assert resp.json()["reset"] == 2
    remaining = session.exec(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id,
            CollectionItem.not_experienced == True,  # noqa: E712
        )
    ).all()
    assert remaining == []


def test_reset_leaves_other_collections_alone(auth_client, make_collection):
    movies, movie_ids = _seed(auth_client, make_collection, ["A", "B"])
    other = make_collection("Other", "movie")
    resp = auth_client.post(
        "/api/media", json={"title": "Z", "media_type": "movie", "collection_id": other, "tags": []}
    )
    auth_client.patch(
        f"/api/media/{resp.json()['id']}/stats?collection_id={other}", json={"not_experienced": True}
    )
    auth_client.patch(
        f"/api/media/{movie_ids['A']}/stats?collection_id={movies}", json={"not_experienced": True}
    )

    auth_client.post(f"/api/collections/{movies}/not-experienced/reset")

    board = auth_client.get(f"/api/leaderboard?collection_id={other}").json()
    assert len(board["not_experienced"]) == 1


def test_reset_requires_ownership(auth_client, client, make_collection):
    collection_id = make_collection("Movies", "movie")
    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})

    assert client.post(f"/api/collections/{collection_id}/not-experienced/reset").status_code == 404
