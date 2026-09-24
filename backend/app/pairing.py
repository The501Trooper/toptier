import random

from sqlmodel import Session, select

from app.models import CollectionItem, MediaItem


class NoEligibleItemsError(Exception):
    pass


def _eligible(session: Session, collection_id: int, tag: str | None):
    rows = session.exec(
        select(CollectionItem, MediaItem)
        .where(CollectionItem.collection_id == collection_id)
        .where(CollectionItem.media_item_id == MediaItem.id)
    ).all()
    if tag is not None:
        rows = [(stats, item) for stats, item in rows if tag in item.tags]

    return [(item, stats) for stats, item in rows if not stats.not_experienced]


def select_matchup(session: Session, collection_id: int, tag: str | None) -> tuple[int, int]:
    eligible = _eligible(session, collection_id, tag)
    if len(eligible) < 2:
        raise NoEligibleItemsError(
            "Not enough eligible items for these filters. Broaden filters or import more items."
        )

    min_match_count = min(stats.match_count for _, stats in eligible)
    pivot_pool = [pair for pair in eligible if pair[1].match_count == min_match_count]
    pivot_item, pivot_stats = random.choice(pivot_pool)

    remaining = [pair for pair in eligible if pair[0].id != pivot_item.id]
    partner_item, _ = min(
        remaining, key=lambda pair: abs(pair[1].elo_rating - pivot_stats.elo_rating)
    )

    return pivot_item.id, partner_item.id


def select_opponent(session: Session, collection_id: int, tag: str | None, keep_item_id: int) -> int:
    """Pick a fresh opponent for an item that is staying on screen.

    Rejecting a title says nothing about the one beside it, so that one keeps
    its place and only its opponent is replaced.
    """
    eligible = _eligible(session, collection_id, tag)
    kept = next((pair for pair in eligible if pair[0].id == keep_item_id), None)
    if kept is None:
        raise NoEligibleItemsError("The item being kept is no longer eligible.")

    remaining = [pair for pair in eligible if pair[0].id != keep_item_id]
    if not remaining:
        raise NoEligibleItemsError(
            "Nothing left to compare against. Broaden filters or import more items."
        )

    partner_item, _ = min(remaining, key=lambda pair: abs(pair[1].elo_rating - kept[1].elo_rating))
    return partner_item.id
