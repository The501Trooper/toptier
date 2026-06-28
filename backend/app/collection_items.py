from sqlmodel import Session, select

from app.models import CollectionItem


def get_or_create_collection_item(session: Session, collection_id: int, media_item_id: int) -> CollectionItem:
    item = session.exec(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id,
            CollectionItem.media_item_id == media_item_id,
        )
    ).first()
    if item is None:
        item = CollectionItem(collection_id=collection_id, media_item_id=media_item_id)
        session.add(item)
        session.commit()
        session.refresh(item)
    return item
