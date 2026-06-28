from app.collection_items import get_or_create_collection_item
from app.models import Collection, MediaItem, MediaSource, MediaType, User


def test_get_or_create_collection_item_creates_default(session):
    user = User(username="tester", password_hash="x")
    item = MediaItem(title="X", media_type=MediaType.movie, source=MediaSource.manual)
    session.add(user)
    session.add(item)
    session.commit()
    session.refresh(user)
    session.refresh(item)

    collection = Collection(user_id=user.id, name="Movies", media_type=MediaType.movie)
    session.add(collection)
    session.commit()
    session.refresh(collection)

    stats = get_or_create_collection_item(session, collection.id, item.id)
    assert stats.elo_rating == 1500.0
    assert stats.match_count == 0
    assert stats.not_experienced is False

    again = get_or_create_collection_item(session, collection.id, item.id)
    assert again.id == stats.id
