from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Collection, CollectionItem, MediaType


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
    items = session.exec(
        select(CollectionItem).where(CollectionItem.collection_id == session_collection.id)
    ).all()
    for item in items:
        session.delete(item)
    session.delete(session_collection)
    session.commit()
