from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.collections_service import (
    add_to_sub_collection,
    create_collection,
    create_sub_collection,
    delete_collection,
    get_owned_collection_or_404,
    list_collection_tags,
    list_collections_with_counts,
    merge_into_parent,
    rename_collection,
    reset_ratings,
)
from app.db import get_session
from app.models import Collection, CollectionItem, User
from app.schemas import CollectionCreate, CollectionRead, CollectionUpdate, SubCollectionAdd, SubCollectionCreate
from app.security import get_current_user

router = APIRouter(prefix="/api/collections", tags=["collections"])


def _to_read(collection: Collection, item_count: int) -> CollectionRead:
    return CollectionRead(
        id=collection.id,
        name=collection.name,
        media_type=collection.media_type,
        item_count=item_count,
        created_at=collection.created_at,
        parent_id=collection.parent_id,
    )


@router.post("", response_model=CollectionRead, status_code=201)
def create(
    data: CollectionCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = create_collection(session, user.id, data.name, data.media_type)
    return _to_read(collection, 0)


@router.get("", response_model=list[CollectionRead])
def list_all(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return [_to_read(c, count) for c, count in list_collections_with_counts(session, user.id)]


@router.patch("/{collection_id}", response_model=CollectionRead)
def rename(
    collection_id: int,
    data: CollectionUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = get_owned_collection_or_404(session, user.id, collection_id)
    collection = rename_collection(session, collection, data.name)
    counts = {c.id: count for c, count in list_collections_with_counts(session, user.id)}
    return _to_read(collection, counts.get(collection.id, 0))


@router.delete("/{collection_id}", status_code=204)
def delete(
    collection_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = get_owned_collection_or_404(session, user.id, collection_id)
    delete_collection(session, collection)


@router.get("/{collection_id}/tags", response_model=list[str])
def list_tags(
    collection_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, collection_id)
    return list_collection_tags(session, collection_id)


@router.post("/{collection_id}/not-experienced/reset")
def reset_not_experienced(
    collection_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Put every skipped item back into the rotation.

    Tastes change and backlogs get watched, so the skipped pile needs a way
    back rather than being a one-way exit from the rankings.
    """
    get_owned_collection_or_404(session, user.id, collection_id)
    rows = session.exec(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id,
            CollectionItem.not_experienced == True,  # noqa: E712
        )
    ).all()
    for row in rows:
        row.not_experienced = False
        session.add(row)
    session.commit()
    return {"reset": len(rows)}


@router.post("/{collection_id}/sub-collections", response_model=CollectionRead, status_code=201)
def create_sub(
    collection_id: int,
    data: SubCollectionCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Build a collection from some of this one's titles, without re-importing them."""
    parent = get_owned_collection_or_404(session, user.id, collection_id)
    child = create_sub_collection(session, parent, data.name, data.media_item_ids, data.fresh)
    return _to_read(child, len(set(data.media_item_ids)))


@router.post("/{collection_id}/ratings/reset")
def reset_collection_ratings(
    collection_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = get_owned_collection_or_404(session, user.id, collection_id)
    return {"reset": reset_ratings(session, collection)}


@router.post("/{collection_id}/merge")
def merge(
    collection_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Carry a sub-collection's order back into the collection it came from."""
    collection = get_owned_collection_or_404(session, user.id, collection_id)
    return {"moved": merge_into_parent(session, collection)}


@router.post("/{collection_id}/items")
def add_items(
    collection_id: int,
    data: SubCollectionAdd,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Add more of the parent's titles to a sub-collection."""
    collection = get_owned_collection_or_404(session, user.id, collection_id)
    added = add_to_sub_collection(session, collection, data.media_item_ids)
    counts = {c.id: count for c, count in list_collections_with_counts(session, user.id)}
    return {"added": added, "collection": _to_read(collection, counts.get(collection.id, 0))}
