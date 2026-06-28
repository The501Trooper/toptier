import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Collection, CollectionItem, MediaItem, MediaSource, MediaType, User, UserMediaStats


def test_create_media_item(session):
    item = MediaItem(title="The Matrix", media_type=MediaType.movie, source=MediaSource.manual, tags=["scifi"])
    session.add(item)
    session.commit()
    session.refresh(item)
    assert item.id is not None
    assert item.tags == ["scifi"]


def test_user_media_stats_unique_constraint(session):
    user = User(username="alice", password_hash="x")
    item = MediaItem(title="X", media_type=MediaType.book, source=MediaSource.manual)
    session.add(user)
    session.add(item)
    session.commit()
    session.refresh(user)
    session.refresh(item)

    session.add(UserMediaStats(user_id=user.id, media_item_id=item.id))
    session.commit()

    session.add(UserMediaStats(user_id=user.id, media_item_id=item.id))
    with pytest.raises(IntegrityError):
        session.commit()


def test_collection_item_unique_constraint(session):
    user = User(username="alice", password_hash="x")
    item = MediaItem(title="X", media_type=MediaType.book, source=MediaSource.manual)
    session.add(user)
    session.add(item)
    session.commit()
    session.refresh(user)
    session.refresh(item)

    collection = Collection(user_id=user.id, name="Books", media_type=MediaType.book)
    session.add(collection)
    session.commit()
    session.refresh(collection)

    session.add(CollectionItem(collection_id=collection.id, media_item_id=item.id))
    session.commit()

    session.add(CollectionItem(collection_id=collection.id, media_item_id=item.id))
    with pytest.raises(IntegrityError):
        session.commit()
