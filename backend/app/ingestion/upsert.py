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
        if data.get("summary") is not None:
            existing.summary = data["summary"]
        if data.get("poster_url") is not None:
            existing.poster_url = data["poster_url"]
        if data.get("tags") is not None:
            existing.tags = data["tags"]
        if data.get("external_ids") is not None:
            existing.external_ids = data["external_ids"]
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
