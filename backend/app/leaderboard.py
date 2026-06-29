from sqlmodel import Session, select

from app.models import CollectionItem, MediaItem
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
            media_type=item.media_type,
            poster_url=item.poster_url,
            elo_rating=stats.elo_rating,
            match_count=stats.match_count,
            tier=get_tier(stats.elo_rating),
            tags=item.tags,
        )
        (not_experienced if stats.not_experienced else ranked).append(entry)

    ranked.sort(key=lambda e: e.elo_rating, reverse=True)
    return LeaderboardRead(ranked=ranked, not_experienced=not_experienced)
