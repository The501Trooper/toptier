from sqlmodel import Session, select

from app.models import MediaItem


def upsert_media_item(session: Session, data: dict) -> MediaItem:
    existing = session.exec(
        select(MediaItem).where(
            MediaItem.title == data["title"],
            MediaItem.media_type == data["media_type"],
            MediaItem.source == data["source"],
        )
    ).first()

    if existing:
        existing.summary = data.get("summary") or existing.summary
        existing.poster_url = data.get("poster_url") or existing.poster_url
        existing.tags = data.get("tags") or existing.tags
        existing.external_ids = data.get("external_ids") or existing.external_ids
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing

    item = MediaItem(
        title=data["title"],
        media_type=data["media_type"],
        source=data["source"],
        summary=data.get("summary"),
        poster_url=data.get("poster_url"),
        tags=data.get("tags") or [],
        external_ids=data.get("external_ids"),
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return item
