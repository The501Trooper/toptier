from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import CollectionItem, MediaItem
from app.posters import public_poster_url
from app.schemas import LeaderboardEntry, LeaderboardRead
from app.tier import get_tier


def build_leaderboard(session: Session, collection_id: int, tag: str | None) -> LeaderboardRead:
    rows = session.exec(
        select(CollectionItem, MediaItem)
        .where(CollectionItem.collection_id == collection_id)
        .where(CollectionItem.media_item_id == MediaItem.id)
    ).all()
    if tag:
        rows = [(stats, item) for stats, item in rows if tag in item.tags]

    ranked: list[LeaderboardEntry] = []
    not_experienced: list[LeaderboardEntry] = []
    for stats, item in rows:
        entry = LeaderboardEntry(
            id=item.id,
            title=item.title,
            year=item.year,
            media_type=item.media_type,
            poster_url=public_poster_url(item.id, item.poster_url),
            elo_rating=stats.effective_rating,
            match_count=stats.match_count,
            tier=get_tier(stats.effective_rating),
            tags=item.tags,
            moved=stats.manual_rating is not None,
            algorithm_rating=stats.elo_rating if stats.manual_rating is not None else None,
        )
        (not_experienced if stats.not_experienced else ranked).append(entry)

    # Title then id break ties, so equal scores keep a stable order and a
    # move past a tied neighbour is visible.
    ranked.sort(key=lambda e: (-e.elo_rating, e.title.casefold(), e.id))
    return LeaderboardRead(ranked=ranked, not_experienced=not_experienced)


# Room left past the top or bottom title when a title is dropped at either
# end and has only one neighbour.
EDGE_STEP = 10.0


def _stats_or_404(session: Session, collection_id: int, media_item_id: int) -> CollectionItem:
    stats = session.exec(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id, CollectionItem.media_item_id == media_item_id
        )
    ).first()
    if stats is None:
        raise HTTPException(status_code=404, detail="That title is not in this collection")
    return stats


def move_entry(session: Session, collection_id: int, media_item_id: int, position: int, tag: str | None) -> None:
    """Put a title at `position` (0 is the top) of the current view, by giving
    it a manual score between the titles that end up either side of it.

    Two neighbours with the same score leave no room between them, so a drop
    between tied titles lands somewhere among the tie.
    """
    stats = _stats_or_404(session, collection_id, media_item_id)
    if stats.not_experienced:
        raise HTTPException(status_code=400, detail="Put this title back before moving it")

    ranked = build_leaderboard(session, collection_id, tag).ranked
    index = next((i for i, e in enumerate(ranked) if e.id == media_item_id), None)
    if index is None:
        raise HTTPException(status_code=400, detail="That title is not in the current view")

    others = ranked[:index] + ranked[index + 1:]
    position = max(0, min(position, len(others)))
    if position == index or not others:
        return  # Dropped where it already was.

    above = others[position - 1].elo_rating if position > 0 else None
    below = others[position].elo_rating if position < len(others) else None
    if above is not None and below is not None:
        new_rating = (above + below) / 2
    elif below is not None:
        new_rating = below + EDGE_STEP
    else:
        new_rating = above - EDGE_STEP

    stats.manual_rating = new_rating
    session.add(stats)
    session.commit()


def unpin_entry(session: Session, collection_id: int, media_item_id: int) -> None:
    stats = _stats_or_404(session, collection_id, media_item_id)
    stats.manual_rating = None
    session.add(stats)
    session.commit()
