from sqlmodel import select

from app.models import ActiveSession, CollectionItem


def _add(auth_client, collection_id, title, tags=None):
    return auth_client.post(
        "/api/media",
        json={"title": title, "media_type": "movie", "collection_id": collection_id, "tags": tags or []},
    ).json()["id"]


def _set_stats(session, collection_id, media_item_id, elo, matches=10, not_experienced=False):
    row = session.exec(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id,
            CollectionItem.media_item_id == media_item_id,
        )
    ).one()
    row.elo_rating = elo
    row.match_count = matches
    row.not_experienced = not_experienced
    session.add(row)
    session.commit()


def _stats(session, collection_id):
    rows = session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection_id)).all()
    return {row.media_item_id: row for row in rows}


def _parent_with_items(auth_client, make_collection, session, ratings):
    """A parent collection holding one item per (title, elo) pair."""
    parent = make_collection("Movies", "movie")
    ids = {}
    for title, elo in ratings:
        ids[title] = _add(auth_client, parent, title)
        _set_stats(session, parent, ids[title], elo)
    return parent, ids


def _create_sub(auth_client, parent, media_item_ids, fresh=False, name="Marvel"):
    return auth_client.post(
        f"/api/collections/{parent}/sub-collections",
        json={"name": name, "media_item_ids": media_item_ids, "fresh": fresh},
    )


def test_sub_collection_copies_the_chosen_items_and_their_ratings(auth_client, make_collection, session):
    parent, ids = _parent_with_items(
        auth_client, make_collection, session, [("Iron Man", 1700), ("Thor", 1400), ("Heat", 1600)]
    )

    resp = _create_sub(auth_client, parent, [ids["Iron Man"], ids["Thor"]])

    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Marvel"
    assert body["media_type"] == "movie"
    assert body["parent_id"] == parent
    assert body["item_count"] == 2

    stats = _stats(session, body["id"])
    assert set(stats) == {ids["Iron Man"], ids["Thor"]}
    assert stats[ids["Iron Man"]].elo_rating == 1700
    assert stats[ids["Iron Man"]].match_count == 10


def test_fresh_sub_collection_starts_every_rating_over(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700), ("Thor", 1400)])

    body = _create_sub(auth_client, parent, list(ids.values()), fresh=True).json()

    for row in _stats(session, body["id"]).values():
        assert row.elo_rating == 1500
        assert row.match_count == 0


def test_skipped_items_stay_skipped_in_the_sub_collection(auth_client, make_collection, session):
    """Starting fresh redoes the comparisons, not the 'haven't seen it' answer."""
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700), ("Eternals", 1500)])
    _set_stats(session, parent, ids["Eternals"], 1500, not_experienced=True)

    body = _create_sub(auth_client, parent, list(ids.values()), fresh=True).json()

    assert _stats(session, body["id"])[ids["Eternals"]].not_experienced is True


def test_sub_collection_rejects_items_not_in_the_parent(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700)])
    other = make_collection("Other", "movie")
    stranger = _add(auth_client, other, "Heat")

    resp = _create_sub(auth_client, parent, [ids["Iron Man"], stranger])

    assert resp.status_code == 400


def test_sub_collection_requires_at_least_one_item(auth_client, make_collection, session):
    parent, _ = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700)])
    assert _create_sub(auth_client, parent, []).status_code == 422


def test_sub_collection_requires_owning_the_parent(auth_client, client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700)])

    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})

    assert _create_sub(client, parent, [ids["Iron Man"]]).status_code == 404


def test_listing_reports_each_collections_parent(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700)])
    sub = _create_sub(auth_client, parent, [ids["Iron Man"]]).json()["id"]

    by_id = {c["id"]: c for c in auth_client.get("/api/collections").json()}

    assert by_id[parent]["parent_id"] is None
    assert by_id[sub]["parent_id"] == parent


def test_deleting_a_parent_keeps_its_sub_collections(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700)])
    sub = _create_sub(auth_client, parent, [ids["Iron Man"]]).json()["id"]

    assert auth_client.delete(f"/api/collections/{parent}").status_code == 204

    remaining = auth_client.get("/api/collections").json()
    assert [(c["id"], c["parent_id"], c["item_count"]) for c in remaining] == [(sub, None, 1)]


def test_restart_resets_every_rating_and_the_pending_matchup(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700), ("Thor", 1400)])
    sub = _create_sub(auth_client, parent, list(ids.values())).json()["id"]
    auth_client.get(f"/api/matchup?collection_id={sub}")

    resp = auth_client.post(f"/api/collections/{sub}/ratings/reset")

    assert resp.status_code == 200
    assert resp.json() == {"reset": 2}
    for row in _stats(session, sub).values():
        assert (row.elo_rating, row.match_count) == (1500, 0)
    active = session.exec(select(ActiveSession).where(ActiveSession.collection_id == sub)).one()
    assert active.current_pair_item_ids is None
    assert active.last_result is None
    # The parent is a separate pool and must be untouched.
    assert _stats(session, parent)[ids["Iron Man"]].elo_rating == 1700


def test_merge_reorders_the_parent_to_match_the_sub_collection(auth_client, make_collection, session):
    """The sub-collection's order is laid onto the parent's existing slots.

    The parent's ratings for these titles mark where in the wider ranking they
    sit; the sub-collection only knows how they compare with each other. So the
    titles swap slots, and nothing outside the sub-collection moves.
    """
    parent, ids = _parent_with_items(
        auth_client,
        make_collection,
        session,
        [("Iron Man", 1700), ("Heat", 1650), ("Thor", 1600), ("Dune", 1550), ("Hulk", 1400)],
    )
    sub = _create_sub(auth_client, parent, [ids["Iron Man"], ids["Thor"], ids["Hulk"]], fresh=True).json()["id"]
    # In the sub-collection Hulk turned out best and Iron Man worst.
    _set_stats(session, sub, ids["Hulk"], 1600)
    _set_stats(session, sub, ids["Thor"], 1500)
    _set_stats(session, sub, ids["Iron Man"], 1400)

    resp = auth_client.post(f"/api/collections/{sub}/merge")

    assert resp.status_code == 200
    assert resp.json() == {"moved": 2}
    stats = _stats(session, parent)
    assert stats[ids["Hulk"]].elo_rating == 1700
    assert stats[ids["Thor"]].elo_rating == 1600
    assert stats[ids["Iron Man"]].elo_rating == 1400
    assert stats[ids["Heat"]].elo_rating == 1650
    assert stats[ids["Dune"]].elo_rating == 1550


def test_merge_marks_moved_titles_for_more_matchups(auth_client, make_collection, session):
    """A title in a new slot hasn't met its new neighbours, so it is brought
    back to the front of the pairing queue with a high K-factor."""
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700), ("Thor", 1400)])
    sub = _create_sub(auth_client, parent, list(ids.values())).json()["id"]
    _set_stats(session, sub, ids["Thor"], 1800)

    auth_client.post(f"/api/collections/{sub}/merge")

    stats = _stats(session, parent)
    assert stats[ids["Thor"]].match_count == 4
    assert stats[ids["Iron Man"]].match_count == 4


def test_merge_leaves_unmoved_titles_alone(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700), ("Thor", 1400)])
    sub = _create_sub(auth_client, parent, list(ids.values())).json()["id"]

    resp = auth_client.post(f"/api/collections/{sub}/merge")

    assert resp.json() == {"moved": 0}
    assert _stats(session, parent)[ids["Iron Man"]].match_count == 10


def test_merge_ignores_titles_skipped_in_the_sub_collection(auth_client, make_collection, session):
    parent, ids = _parent_with_items(
        auth_client, make_collection, session, [("Iron Man", 1700), ("Thor", 1600), ("Hulk", 1400)]
    )
    sub = _create_sub(auth_client, parent, list(ids.values())).json()["id"]
    _set_stats(session, sub, ids["Iron Man"], 1700, not_experienced=True)
    _set_stats(session, sub, ids["Hulk"], 1650)

    auth_client.post(f"/api/collections/{sub}/merge")

    stats = _stats(session, parent)
    assert stats[ids["Iron Man"]].elo_rating == 1700
    assert stats[ids["Iron Man"]].not_experienced is False
    assert stats[ids["Hulk"]].elo_rating == 1600
    assert stats[ids["Thor"]].elo_rating == 1400


def test_merge_brings_back_a_title_skipped_only_in_the_parent(auth_client, make_collection, session):
    """Seen it since: ranked in the sub-collection, it slots in between its
    sub-collection neighbours rather than staying skipped."""
    parent, ids = _parent_with_items(
        auth_client, make_collection, session, [("Iron Man", 1700), ("Eternals", 1500), ("Thor", 1400)]
    )
    _set_stats(session, parent, ids["Eternals"], 1500, not_experienced=True)
    sub = _create_sub(auth_client, parent, list(ids.values())).json()["id"]
    _set_stats(session, sub, ids["Eternals"], 1550, not_experienced=False)

    auth_client.post(f"/api/collections/{sub}/merge")

    eternals = _stats(session, parent)[ids["Eternals"]]
    assert eternals.not_experienced is False
    assert eternals.elo_rating == 1550
    assert eternals.match_count == 4


def test_merge_clears_the_parents_undo(auth_client, make_collection, session):
    """Undo restores a snapshot taken before the merge, which would quietly
    put the old ratings back."""
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700), ("Thor", 1400)])
    sub = _create_sub(auth_client, parent, list(ids.values())).json()["id"]
    auth_client.get(f"/api/matchup?collection_id={parent}")
    active = session.exec(select(ActiveSession).where(ActiveSession.collection_id == parent)).one()
    active.last_result = {"pair": [], "items": []}
    session.add(active)
    session.commit()

    auth_client.post(f"/api/collections/{sub}/merge")

    session.refresh(active)
    assert active.last_result is None


def test_merge_requires_a_parent(auth_client, make_collection):
    standalone = make_collection("Movies", "movie")
    assert auth_client.post(f"/api/collections/{standalone}/merge").status_code == 400


def _add_to_sub(auth_client, sub, media_item_ids):
    return auth_client.post(f"/api/collections/{sub}/items", json={"media_item_ids": media_item_ids})


def test_adding_titles_copies_the_parents_rating_as_unsettled(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700), ("Thor", 1400)])
    sub = _create_sub(auth_client, parent, [ids["Iron Man"]]).json()["id"]

    resp = _add_to_sub(auth_client, sub, [ids["Thor"]])

    assert resp.status_code == 200
    assert resp.json()["added"] == 1
    assert resp.json()["collection"]["item_count"] == 2
    thor = _stats(session, sub)[ids["Thor"]]
    assert thor.elo_rating == 1400
    assert thor.match_count == 4


def test_adding_a_title_already_present_changes_nothing(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700)])
    sub = _create_sub(auth_client, parent, [ids["Iron Man"]], fresh=True).json()["id"]

    resp = _add_to_sub(auth_client, sub, [ids["Iron Man"]])

    assert resp.json()["added"] == 0
    assert _stats(session, sub)[ids["Iron Man"]].elo_rating == 1500


def test_adding_rejects_titles_not_in_the_parent(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700)])
    sub = _create_sub(auth_client, parent, [ids["Iron Man"]]).json()["id"]
    stranger = _add(auth_client, make_collection("Other", "movie"), "Heat")

    assert _add_to_sub(auth_client, sub, [stranger]).status_code == 400


def test_adding_requires_a_sub_collection(auth_client, make_collection, session):
    parent, ids = _parent_with_items(auth_client, make_collection, session, [("Iron Man", 1700)])
    assert _add_to_sub(auth_client, parent, [ids["Iron Man"]]).status_code == 400
