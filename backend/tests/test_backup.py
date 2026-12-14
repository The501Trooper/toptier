import json

from sqlmodel import select

from app.models import CollectionItem, MediaItem


def _add(client, collection_id, title, tags=None):
    return client.post(
        "/api/media",
        json={"title": title, "media_type": "movie", "collection_id": collection_id, "tags": tags or []},
    ).json()["id"]


def _set_stats(session, collection_id, media_item_id, elo, matches=0, not_experienced=False):
    row = session.exec(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id, CollectionItem.media_item_id == media_item_id
        )
    ).one()
    row.elo_rating, row.match_count, row.not_experienced = elo, matches, not_experienced
    session.add(row)
    session.commit()


def _restore(client, payload, filename="backup.json"):
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return client.post("/api/backup/restore", files={"file": (filename, body, "application/json")})


def _library(auth_client, make_collection, session):
    """Movies (Iron Man 1700, Heat 1600, Thor skipped) with a Marvel sub-collection."""
    movies = make_collection("Movies", "movie")
    ids = {title: _add(auth_client, movies, title, ["tag-" + title]) for title in ("Iron Man", "Thor", "Heat")}
    _set_stats(session, movies, ids["Iron Man"], 1700, matches=12)
    _set_stats(session, movies, ids["Thor"], 1400, not_experienced=True)
    _set_stats(session, movies, ids["Heat"], 1600, matches=8)
    marvel = auth_client.post(
        f"/api/collections/{movies}/sub-collections",
        json={"name": "Marvel", "media_item_ids": [ids["Iron Man"], ids["Thor"]], "fresh": True},
    ).json()["id"]
    return movies, marvel, ids


def _login_as_other(client):
    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})


def test_backup_holds_every_collection_rating_and_title(auth_client, make_collection, session):
    _library(auth_client, make_collection, session)

    resp = auth_client.get("/api/backup")

    assert resp.status_code == 200
    assert "attachment" in resp.headers["content-disposition"]
    backup = resp.json()
    assert (backup["format"], backup["version"]) == ("toptier-backup", 1)
    by_name = {c["name"]: c for c in backup["collections"]}
    assert by_name["Marvel"]["parent_key"] == by_name["Movies"]["key"]
    items = {i["media"]["title"]: i for i in by_name["Movies"]["items"]}
    assert items["Iron Man"]["elo_rating"] == 1700
    assert items["Iron Man"]["match_count"] == 12
    assert items["Iron Man"]["media"]["tags"] == ["tag-Iron Man"]
    assert items["Thor"]["not_experienced"] is True


def test_backup_only_holds_the_users_own_collections(auth_client, client, make_collection, session):
    _library(auth_client, make_collection, session)
    _login_as_other(client)

    assert client.get("/api/backup").json()["collections"] == []


def test_restore_onto_another_account_reproduces_the_library(auth_client, client, make_collection, session):
    _library(auth_client, make_collection, session)
    backup = auth_client.get("/api/backup").json()
    _login_as_other(client)

    resp = _restore(client, backup)

    assert resp.status_code == 200
    assert resp.json() == {"collections": 2, "items": 5}
    restored = {c["name"]: c for c in client.get("/api/collections").json()}
    assert restored["Marvel"]["parent_id"] == restored["Movies"]["id"]
    board = client.get(f"/api/leaderboard?collection_id={restored['Movies']['id']}").json()
    assert [(e["title"], e["elo_rating"]) for e in board["ranked"]] == [("Iron Man", 1700), ("Heat", 1600)]
    assert [e["title"] for e in board["not_experienced"]] == ["Thor"]
    # The titles already in the catalog are reused, not duplicated.
    assert len(session.exec(select(MediaItem)).all()) == 3


def test_restore_onto_an_empty_install_recreates_the_titles(auth_client, make_collection, session):
    _library(auth_client, make_collection, session)
    backup = auth_client.get("/api/backup").json()
    for collection in auth_client.get("/api/collections").json():
        auth_client.delete(f"/api/collections/{collection['id']}")
    assert session.exec(select(MediaItem)).all() == []

    _restore(auth_client, backup)

    titles = {m.title: m for m in session.exec(select(MediaItem)).all()}
    assert set(titles) == {"Iron Man", "Thor", "Heat"}
    assert titles["Heat"].tags == ["tag-Heat"]


def test_restore_never_overwrites_and_names_copies_apart(auth_client, make_collection, session):
    movies, _, ids = _library(auth_client, make_collection, session)
    backup = auth_client.get("/api/backup").json()
    _set_stats(session, movies, ids["Iron Man"], 1900)

    _restore(auth_client, backup)
    _restore(auth_client, backup)

    names = sorted(c["name"] for c in auth_client.get("/api/collections").json())
    assert names == [
        "Marvel", "Marvel (restored 2)", "Marvel (restored)",
        "Movies", "Movies (restored 2)", "Movies (restored)",
    ]
    board = auth_client.get(f"/api/leaderboard?collection_id={movies}").json()
    assert board["ranked"][0]["elo_rating"] == 1900


def test_restore_rejects_a_file_that_is_not_a_backup(auth_client):
    assert _restore(auth_client, b"not json at all").status_code == 400
    assert _restore(auth_client, [{"title": "Dune"}]).status_code == 400
    assert _restore(auth_client, {"format": "toptier-backup", "version": 99, "collections": []}).status_code == 400


def test_a_damaged_backup_restores_nothing(auth_client, make_collection, session):
    _library(auth_client, make_collection, session)
    backup = auth_client.get("/api/backup").json()
    backup["collections"][-1]["items"][0]["media"]["media_type"] = "vinyl"
    before = auth_client.get("/api/collections").json()

    assert _restore(auth_client, backup).status_code == 400
    assert auth_client.get("/api/collections").json() == before


def test_restore_survives_a_parent_listed_after_its_child(auth_client):
    item = {"media": {"title": "Dune", "media_type": "movie", "source": "manual"}, "elo_rating": 1600}
    backup = {
        "format": "toptier-backup",
        "version": 1,
        "collections": [
            {"key": 2, "name": "Villeneuve", "media_type": "movie", "parent_key": 1, "items": [item]},
            {"key": 1, "name": "Movies", "media_type": "movie", "items": [item]},
        ],
    }

    assert _restore(auth_client, backup).status_code == 200

    by_name = {c["name"]: c for c in auth_client.get("/api/collections").json()}
    assert by_name["Villeneuve"]["parent_id"] == by_name["Movies"]["id"]


def test_backup_requires_auth(client):
    assert client.get("/api/backup").status_code == 401
    assert _restore(client, {"format": "toptier-backup", "version": 1, "collections": []}).status_code == 401


def test_backup_round_trips_years_and_keeps_doubles_apart(auth_client, client, session):
    movies = auth_client.post("/api/collections", json={"name": "Movies", "media_type": "movie"}).json()["id"]
    for year in (1984, 2021):
        auth_client.post(
            "/api/media",
            json={"title": "Dune", "media_type": "movie", "year": year, "collection_id": movies, "tags": []},
        )
    backup = auth_client.get("/api/backup").json()
    _login_as_other(client)

    _restore(client, backup)

    restored = client.get("/api/collections").json()[0]["id"]
    board = client.get(f"/api/leaderboard?collection_id={restored}").json()
    assert sorted(e["year"] for e in board["ranked"]) == [1984, 2021]


def test_backups_made_before_the_rename_still_restore(auth_client):
    # The app was called MediaRanker; backups downloaded then say so.
    item = {"media": {"title": "Dune", "media_type": "movie", "source": "manual"}, "elo_rating": 1600}
    legacy = {
        "format": "mediaranker-backup",
        "version": 1,
        "collections": [{"key": 1, "name": "Movies", "media_type": "movie", "items": [item]}],
    }

    assert _restore(auth_client, legacy).status_code == 200
    assert "Movies" in {c["name"] for c in auth_client.get("/api/collections").json()}


def test_new_backups_are_labelled_toptier(auth_client):
    assert auth_client.get("/api/backup").json()["format"] == "toptier-backup"
