from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import ActiveSession, Collection, CollectionItem, MediaItem, MediaType
from app.posters import remove_for_item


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
                remove_for_item(media_item_id)

    # Sub-collections hold their own copies of every rating, so they survive
    # their parent; they just have nowhere left to merge into.
    children = session.exec(
        select(Collection).where(Collection.parent_id == session_collection.id)
    ).all()
    for child in children:
        child.parent_id = None
        session.add(child)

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


# A title that changed slots in a merge, or just joined a sub-collection, has
# never met its new neighbours. Capping its match count puts it back near the
# front of the pairing queue with the highest K-factor, so a few matchups
# settle it.
UNSETTLED_MATCH_COUNT_CAP = 4
# How far past its only ranked neighbour a returning title is placed when it
# lands at the top or bottom of the sub-collection's order.
MERGE_EDGE_GAP = 50.0


def _items_by_media_id(session: Session, collection_id: int) -> dict[int, CollectionItem]:
    rows = session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection_id)).all()
    return {row.media_item_id: row for row in rows}


def _clear_active_sessions(session: Session, collection_id: int, *, keep_pair: bool) -> None:
    rows = session.exec(select(ActiveSession).where(ActiveSession.collection_id == collection_id)).all()
    for active in rows:
        if not keep_pair:
            active.current_pair_item_ids = None
        # Undo restores a snapshot taken before this change, which would
        # quietly put the old ratings back.
        active.last_result = None
        session.add(active)


def create_sub_collection(
    session: Session, parent: Collection, name: str, media_item_ids: list[int], fresh: bool
) -> Collection:
    parent_items = _items_by_media_id(session, parent.id)
    if any(media_id not in parent_items for media_id in media_item_ids):
        raise HTTPException(status_code=400, detail="Some titles are not in the parent collection")

    child = Collection(user_id=parent.user_id, name=name, media_type=parent.media_type, parent_id=parent.id)
    session.add(child)
    session.flush()

    for media_id in dict.fromkeys(media_item_ids):
        source = parent_items[media_id]
        copy = CollectionItem(collection_id=child.id, media_item_id=media_id, not_experienced=source.not_experienced)
        if not fresh:
            copy.elo_rating = source.elo_rating
            copy.match_count = source.match_count
            copy.manual_rating = source.manual_rating
        session.add(copy)

    session.commit()
    session.refresh(child)
    return child


def reset_ratings(session: Session, collection: Collection) -> int:
    """Start every comparison in a collection over; skipped titles stay skipped."""
    rows = list(_items_by_media_id(session, collection.id).values())
    for row in rows:
        row.elo_rating = 1500.0
        row.match_count = 0
        row.manual_rating = None
        session.add(row)
    _clear_active_sessions(session, collection.id, keep_pair=False)
    session.commit()
    return len(rows)


def _fill_unslotted(ratings: list[float | None], fallback: list[float]) -> list[float]:
    """Place each title without a parent slot between its ranked neighbours."""
    filled = list(ratings)
    for index, rating in enumerate(ratings):
        if rating is not None:
            continue
        above = next((r for r in reversed(ratings[:index]) if r is not None), None)
        below = next((r for r in ratings[index + 1:] if r is not None), None)
        if above is not None and below is not None:
            filled[index] = (above + below) / 2
        elif above is not None:
            filled[index] = above - MERGE_EDGE_GAP
        elif below is not None:
            filled[index] = below + MERGE_EDGE_GAP
        else:
            filled[index] = fallback[index]
    return filled


def merge_into_parent(session: Session, child: Collection) -> int:
    """Lay a sub-collection's order onto its parent and return how many moved.

    The parent's ratings for these titles mark where they sit in the wider
    ranking; the sub-collection only knows how they compare with each other.
    So the titles trade the parent's existing slots among themselves, best
    slot to the sub-collection's best title, and nothing outside the
    sub-collection moves. A title skipped in the parent but ranked here has
    no slot, so it is placed between its neighbours in the new order.
    """
    if child.parent_id is None:
        raise HTTPException(status_code=400, detail="This collection has no parent to merge into")

    parent_items = _items_by_media_id(session, child.parent_id)
    ordered = sorted(
        (
            row
            for row in _items_by_media_id(session, child.id).values()
            if not row.not_experienced and row.media_item_id in parent_items
        ),
        key=lambda row: row.effective_rating,
        reverse=True,
    )
    targets = [parent_items[row.media_item_id] for row in ordered]

    slots = iter(sorted((t.effective_rating for t in targets if not t.not_experienced), reverse=True))
    new_ratings = _fill_unslotted(
        [None if t.not_experienced else next(slots) for t in targets],
        [row.effective_rating for row in ordered],
    )

    moved = 0
    for target, rating in zip(targets, new_ratings):
        if target.effective_rating == rating and not target.not_experienced:
            continue
        # The sub-collection's order replaces any hand-placement here.
        target.elo_rating = rating
        target.manual_rating = None
        target.not_experienced = False
        target.match_count = min(target.match_count, UNSETTLED_MATCH_COUNT_CAP)
        session.add(target)
        moved += 1

    _clear_active_sessions(session, child.parent_id, keep_pair=True)
    session.commit()
    return moved


def add_to_sub_collection(session: Session, child: Collection, media_item_ids: list[int]) -> int:
    """Copy more of the parent's titles into a sub-collection; return how many were new.

    The parent's rating is the best first guess at where a title sits, but it
    has not been compared within this group, so it is marked unsettled.
    """
    if child.parent_id is None:
        raise HTTPException(status_code=400, detail="Only a sub-collection takes titles from a parent")

    parent_items = _items_by_media_id(session, child.parent_id)
    if any(media_id not in parent_items for media_id in media_item_ids):
        raise HTTPException(status_code=400, detail="Some titles are not in the parent collection")

    existing = _items_by_media_id(session, child.id)
    added = 0
    for media_id in dict.fromkeys(media_item_ids):
        if media_id in existing:
            continue
        source = parent_items[media_id]
        session.add(
            CollectionItem(
                collection_id=child.id,
                media_item_id=media_id,
                elo_rating=source.elo_rating,
                match_count=min(source.match_count, UNSETTLED_MATCH_COUNT_CAP),
                not_experienced=source.not_experienced,
            )
        )
        added += 1
    session.commit()
    return added
