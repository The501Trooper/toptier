import pytest

from app.models import MediaItem, MediaSource, MediaType
from app.pairing import NoEligibleItemsError, select_matchup
from app.stats import get_or_create_stats


def make_item(session, title, media_type=MediaType.movie):
    item = MediaItem(title=title, media_type=media_type, source=MediaSource.manual)
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def test_select_matchup_raises_when_fewer_than_two_eligible(session):
    make_item(session, "Only One")
    with pytest.raises(NoEligibleItemsError):
        select_matchup(session, user_id=1, media_type=None, tag=None)


def test_select_matchup_excludes_not_experienced(session):
    a = make_item(session, "A")
    b = make_item(session, "B")
    c = make_item(session, "C")
    stats_b = get_or_create_stats(session, 1, b.id)
    stats_b.not_experienced = True
    session.add(stats_b)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, user_id=1, media_type=None, tag=None)
        assert b.id not in (x, y)
        assert {x, y} <= {a.id, c.id}


def test_select_matchup_prefers_lowest_match_count(session):
    a = make_item(session, "A")
    b = make_item(session, "B")
    c = make_item(session, "C")
    stats_a = get_or_create_stats(session, 1, a.id)
    stats_a.match_count = 5
    stats_b = get_or_create_stats(session, 1, b.id)
    stats_b.match_count = 5
    session.add(stats_a)
    session.add(stats_b)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, user_id=1, media_type=None, tag=None)
        assert c.id in (x, y)
