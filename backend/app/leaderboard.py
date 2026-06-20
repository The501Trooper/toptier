from sqlmodel import Session, select

from app.models import MediaItem, MediaType
from app.schemas import LeaderboardEntry, LeaderboardRead
from app.stats import get_or_create_stats
from app.tier import get_tier


def build_leaderboard(
    session: Session, user_id: int, media_type: MediaType | None, tag: str | None
) -> LeaderboardRead:
    query = select(MediaItem)
    if media_type:
        query = query.where(MediaItem.media_type == media_type)
    items = session.exec(query).all()
    if tag:
        items = [i for i in items if tag in i.tags]

    ranked: list[LeaderboardEntry] = []
    not_experienced: list[LeaderboardEntry] = []
    for item in items:
        stats = get_or_create_stats(session, user_id, item.id)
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
