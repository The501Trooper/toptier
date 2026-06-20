from sqlmodel import Session, select

from app.models import UserMediaStats


def get_or_create_stats(session: Session, user_id: int, media_item_id: int) -> UserMediaStats:
    stats = session.exec(
        select(UserMediaStats).where(
            UserMediaStats.user_id == user_id,
            UserMediaStats.media_item_id == media_item_id,
        )
    ).first()
    if stats is None:
        stats = UserMediaStats(user_id=user_id, media_item_id=media_item_id)
        session.add(stats)
        session.commit()
        session.refresh(stats)
    return stats
