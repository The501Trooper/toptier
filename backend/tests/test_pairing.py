import pytest

from app.collection_items import get_or_create_collection_item
from app.models import Collection, MediaItem, MediaSource, MediaType, User
from app.pairing import NoEligibleItemsError, select_matchup


def make_collection_with_items(session, titles, media_type=MediaType.movie):
    user = User(username=f"u{id(titles)}", password_hash="x")
    session.add(user)
    session.commit()
    session.refresh(user)

    collection = Collection(user_id=user.id, name="C", media_type=media_type)
    session.add(collection)
    session.commit()
    session.refresh(collection)

    items = []
    for title in titles:
        item = MediaItem(title=title, media_type=media_type, source=MediaSource.manual)
        session.add(item)
        session.commit()
        session.refresh(item)
        get_or_create_collection_item(session, collection.id, item.id)
        items.append(item)
    return collection, items


def test_select_matchup_raises_when_fewer_than_two_eligible(session):
    collection, _ = make_collection_with_items(session, ["Only One"])
    with pytest.raises(NoEligibleItemsError):
        select_matchup(session, collection.id, tag=None)


def test_select_matchup_excludes_not_experienced(session):
    collection, (a, b, c) = make_collection_with_items(session, ["A", "B", "C"])
    stats_b = get_or_create_collection_item(session, collection.id, b.id)
    stats_b.not_experienced = True
    session.add(stats_b)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, collection.id, tag=None)
        assert b.id not in (x, y)
        assert {x, y} <= {a.id, c.id}


def test_select_matchup_prefers_lowest_match_count(session):
    collection, (a, b, c) = make_collection_with_items(session, ["A", "B", "C"])
    stats_a = get_or_create_collection_item(session, collection.id, a.id)
    stats_a.match_count = 5
    stats_b = get_or_create_collection_item(session, collection.id, b.id)
    stats_b.match_count = 5
    session.add(stats_a)
    session.add(stats_b)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, collection.id, tag=None)
        assert c.id in (x, y)


def test_select_matchup_only_considers_items_in_the_collection(session):
    collection, (a, b) = make_collection_with_items(session, ["A", "B"])
    outside_item = MediaItem(title="Outside", media_type=MediaType.movie, source=MediaSource.manual)
    session.add(outside_item)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, collection.id, tag=None)
        assert outside_item.id not in (x, y)
