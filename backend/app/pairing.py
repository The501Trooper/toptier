import random

from sqlmodel import Session, select

from app.models import MediaItem, MediaType
from app.stats import get_or_create_stats


class NoEligibleItemsError(Exception):
    pass


def select_matchup(
    session: Session,
    user_id: int,
    media_type: MediaType | None,
    tag: str | None,
) -> tuple[int, int]:
    query = select(MediaItem)
    if media_type is not None:
        query = query.where(MediaItem.media_type == media_type)
    candidates = session.exec(query).all()
    if tag is not None:
        candidates = [c for c in candidates if tag in c.tags]

    eligible = []
    for item in candidates:
        stats = get_or_create_stats(session, user_id, item.id)
        if not stats.not_experienced:
            eligible.append((item, stats))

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
