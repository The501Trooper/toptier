from app.models import MediaItem, MediaSource, MediaType
from app.stats import get_or_create_stats


def test_get_or_create_stats_creates_default(session):
    item = MediaItem(title="X", media_type=MediaType.movie, source=MediaSource.manual)
    session.add(item)
    session.commit()
    session.refresh(item)

    stats = get_or_create_stats(session, user_id=1, media_item_id=item.id)
    assert stats.elo_rating == 1500.0
    assert stats.match_count == 0
    assert stats.not_experienced is False

    again = get_or_create_stats(session, user_id=1, media_item_id=item.id)
    assert again.id == stats.id
