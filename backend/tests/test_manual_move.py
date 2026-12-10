from sqlmodel import select

from app.models import CollectionItem


def _add(client, collection_id, title, tags=None):
    return client.post(
        "/api/media",
        json={"title": title, "media_type": "movie", "collection_id": collection_id, "tags": tags or []},
    ).json()["id"]


def _set(session, collection_id, media_item_id, elo, not_experienced=False):
    row = session.exec(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id, CollectionItem.media_item_id == media_item_id
        )
    ).one()
    row.elo_rating, row.not_experienced = elo, not_experienced
    session.add(row)
    session.commit()


def _board(auth_client, collection_id, tag=None):
    url = f"/api/leaderboard?collection_id={collection_id}" + (f"&tag={tag}" if tag else "")
    return auth_client.get(url).json()


def _order(board):
    return [e["title"] for e in board["ranked"]]


def _move(auth_client, collection_id, media_item_id, position, tag=None):
    return auth_client.post(
        "/api/leaderboard/move",
        json={"collection_id": collection_id, "media_item_id": media_item_id, "position": position, "tag": tag},
    )


def _library(auth_client, make_collection, session, ratings):
    collection = make_collection("Movies", "movie")
    ids = {}
    for title, elo, *tags in ratings:
        ids[title] = _add(auth_client, collection, title, tags)
        _set(session, collection, ids[title], elo)
    return collection, ids


RATINGS = [("Heat", 1700), ("Dune", 1600), ("Alien", 1500), ("Jaws", 1400)]


def test_dropping_between_two_titles_lands_between_them(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)

    resp = _move(auth_client, collection, ids["Alien"], 1)

    assert resp.status_code == 200
    assert _order(resp.json()) == ["Heat", "Alien", "Dune", "Jaws"]
    alien = resp.json()["ranked"][1]
    assert alien["moved"] is True
    assert alien["elo_rating"] == 1650  # halfway between Heat and Dune
    assert alien["algorithm_rating"] == 1500
    assert alien["tier"] == "A"


def test_dragging_down_lands_between_the_new_neighbours(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)

    board = _move(auth_client, collection, ids["Heat"], 1).json()

    assert _order(board) == ["Dune", "Heat", "Alien", "Jaws"]


def test_dropping_at_the_top_steps_past_the_top_title(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)

    board = _move(auth_client, collection, ids["Dune"], 0).json()

    assert _order(board) == ["Dune", "Heat", "Alien", "Jaws"]
    assert board["ranked"][0]["elo_rating"] == 1710


def test_dropping_a_title_where_it_already_is_changes_nothing(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)

    board = _move(auth_client, collection, ids["Heat"], 0).json()

    assert _order(board) == ["Heat", "Dune", "Alien", "Jaws"]
    assert board["ranked"][0]["moved"] is False


def test_a_drop_between_tied_titles_lands_among_them(auth_client, make_collection, session):
    collection, ids = _library(
        auth_client, make_collection, session, [("Heat", 1600), ("Dune", 1600), ("Alien", 1500)]
    )

    board = _move(auth_client, collection, ids["Alien"], 1).json()

    assert _order(board).index("Alien") < _order(board).index("Dune")


def test_matchups_keep_moving_the_algorithm_score_but_not_the_place(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)
    _move(auth_client, collection, ids["Alien"], 1)

    _set(session, collection, ids["Alien"], 1300)

    board = _board(auth_client, collection)
    assert _order(board) == ["Heat", "Alien", "Dune", "Jaws"]
    assert board["ranked"][1]["algorithm_rating"] == 1300


def test_unpin_returns_a_title_to_the_algorithms_place(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)
    _move(auth_client, collection, ids["Alien"], 1)

    resp = auth_client.post(
        "/api/leaderboard/unpin", json={"collection_id": collection, "media_item_id": ids["Alien"]}
    )

    assert _order(resp.json()) == ["Heat", "Dune", "Alien", "Jaws"]
    assert resp.json()["ranked"][2]["moved"] is False
    assert resp.json()["ranked"][2]["algorithm_rating"] is None


def test_positions_under_a_tag_filter_count_only_that_view(auth_client, make_collection, session):
    collection, ids = _library(
        auth_client,
        make_collection,
        session,
        [("Heat", 1700, "crime"), ("Dune", 1600, "scifi"), ("Alien", 1500, "scifi"), ("Jaws", 1400, "crime")],
    )

    board = _move(auth_client, collection, ids["Jaws"], 0, tag="crime").json()

    assert _order(board) == ["Jaws", "Heat"]


def test_a_skipped_title_cannot_be_moved(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)
    _set(session, collection, ids["Jaws"], 1400, not_experienced=True)

    assert _move(auth_client, collection, ids["Jaws"], 0).status_code == 400


def test_a_title_outside_the_current_view_cannot_be_moved(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, [("Heat", 1700, "crime"), ("Dune", 1600)])

    assert _move(auth_client, collection, ids["Dune"], 0, tag="crime").status_code == 400


def test_moving_requires_owning_the_collection(auth_client, client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)
    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})

    assert _move(client, collection, ids["Alien"], 1).status_code == 404


def test_restarting_rankings_clears_manual_moves(auth_client, make_collection, session):
    parent, ids = _library(auth_client, make_collection, session, RATINGS)
    sub = auth_client.post(
        f"/api/collections/{parent}/sub-collections",
        json={"name": "Some", "media_item_ids": list(ids.values()), "fresh": False},
    ).json()["id"]
    _move(auth_client, sub, ids["Jaws"], 2)

    auth_client.post(f"/api/collections/{sub}/ratings/reset")

    assert not any(e["moved"] for e in _board(auth_client, sub)["ranked"])


def test_merge_carries_a_hand_placed_order_to_the_parent(auth_client, make_collection, session):
    parent, ids = _library(auth_client, make_collection, session, RATINGS)
    sub = auth_client.post(
        f"/api/collections/{parent}/sub-collections",
        json={"name": "Some", "media_item_ids": [ids["Heat"], ids["Jaws"]], "fresh": False},
    ).json()["id"]
    _move(auth_client, sub, ids["Jaws"], 0)

    auth_client.post(f"/api/collections/{sub}/merge")

    board = _board(auth_client, parent)
    assert _order(board) == ["Jaws", "Dune", "Alien", "Heat"]
    assert not any(e["moved"] for e in board["ranked"])


def test_backup_keeps_manual_moves(auth_client, client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)
    _move(auth_client, collection, ids["Alien"], 1)
    backup = auth_client.get("/api/backup").json()

    import json

    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    client.post(
        "/api/backup/restore", files={"file": ("b.json", json.dumps(backup).encode(), "application/json")}
    )

    restored = client.get("/api/collections").json()[0]["id"]
    board = _board(client, restored)
    assert _order(board) == ["Heat", "Alien", "Dune", "Jaws"]
    assert board["ranked"][1]["algorithm_rating"] == 1500


def test_a_title_can_be_dragged_several_places_at_once(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)

    board = _move(auth_client, collection, ids["Jaws"], 0).json()

    assert _order(board) == ["Jaws", "Heat", "Dune", "Alien"]
    assert board["ranked"][0]["elo_rating"] == 1710


def test_dropping_at_the_bottom_steps_past_the_last_title(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)

    board = _move(auth_client, collection, ids["Heat"], 3).json()

    assert _order(board) == ["Dune", "Alien", "Jaws", "Heat"]
    assert board["ranked"][3]["elo_rating"] == 1390


def test_a_position_past_the_end_means_the_end(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)

    board = _move(auth_client, collection, ids["Heat"], 99).json()

    assert _order(board)[-1] == "Heat"


def test_a_negative_position_is_rejected(auth_client, make_collection, session):
    collection, ids = _library(auth_client, make_collection, session, RATINGS)
    assert _move(auth_client, collection, ids["Heat"], -1).status_code == 422
