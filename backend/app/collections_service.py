from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import ActiveSession, Collection, CollectionItem, MediaItem, MediaType


def create_collection(session: Session, user_id: int, name: str, media_type: MediaType) -> Collection:
    collection = Collection(user_id=user_id, name=name, media_type=media_type)
    session.add(collection)
    session.commit()
    session.refresh(collection)
    return collection


def get_owned_collection_or_404(session: Session, user_id: int, collection_id: int) -> Collection:
    collection = session.get(Collection, collection_id)
    if collection is None or collection.user_id != user_id:
        raise HTTPException(status_code=404, detail="Collection not found")
    return collection


def _item_count(session: Session, collection_id: int) -> int:
    return len(
        session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection_id)).all()
    )


def list_collections_with_counts(session: Session, user_id: int) -> list[tuple[Collection, int]]:
    collections = session.exec(select(Collection).where(Collection.user_id == user_id)).all()
    return [(c, _item_count(session, c.id)) for c in collections]


def rename_collection(session: Session, collection: Collection, name: str) -> Collection:
    collection.name = name
    session.add(collection)
    session.commit()
    session.refresh(collection)
    return collection


def delete_collection(session: Session, session_collection: Collection) -> None:
    """Delete a collection and everything only it could reach.

    A MediaItem is keyed independently of collections, so it can legitimately
    be shared. Deleting only the CollectionItem links used to strand any item
    the collection was the sole holder of: reachable by no query the app makes,
    but resident forever. Each item is therefore reclaimed only once its last
    remaining link is gone.
    """
    links = session.exec(
        select(CollectionItem).where(CollectionItem.collection_id == session_collection.id)
    ).all()
    media_item_ids = {link.media_item_id for link in links}
    for link in links:
        session.delete(link)
    session.flush()

    for media_item_id in media_item_ids:
        still_linked = session.exec(
            select(CollectionItem).where(CollectionItem.media_item_id == media_item_id)
        ).first()
        if still_linked is None:
            media_item = session.get(MediaItem, media_item_id)
            if media_item is not None:
                session.delete(media_item)

    # ActiveSession carries a collection_id, so a stale row would point at a
    # collection that no longer exists.
    active_sessions = session.exec(
        select(ActiveSession).where(ActiveSession.collection_id == session_collection.id)
    ).all()
    for active_session in active_sessions:
        session.delete(active_session)

    session.delete(session_collection)
    session.commit()


def list_collection_tags(session: Session, collection_id: int) -> list[str]:
    """Distinct tags in use by a collection's items, sorted.

    Tags are stored as a JSON column rather than their own table, so there is
    nothing to SELECT DISTINCT on — the set is assembled in Python. Collections
    here run to a few thousand items, which this handles comfortably; a tags
    table would be the answer if that changed.
    """
    rows = session.exec(
        select(MediaItem)
        .where(CollectionItem.collection_id == collection_id)
        .where(CollectionItem.media_item_id == MediaItem.id)
    ).all()
    return sorted({tag for item in rows for tag in (item.tags or [])})
