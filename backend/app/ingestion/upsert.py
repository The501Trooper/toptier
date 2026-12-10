from sqlmodel import Session, select

from app.models import MediaItem


def _find_existing(session: Session, data: dict) -> MediaItem | None:
    """The catalog entry this incoming title is, if any.

    The year tells same-named titles apart. An entry saved before years were
    recorded has none, so the first incoming title with a year claims it and
    fills it in; that is how a re-import splits apart doubles that used to be
    merged, while the claimed entry keeps its rankings.
    """
    candidates = session.exec(
        select(MediaItem)
        .where(
            MediaItem.title == data["title"],
            MediaItem.media_type == data["media_type"],
            MediaItem.source == data["source"],
        )
        .order_by(MediaItem.id)
    ).all()
    year = data.get("year")
    if year is None:
        return next((c for c in candidates if c.year is None), candidates[0] if candidates else None)
    return next((c for c in candidates if c.year == year), None) or next(
        (c for c in candidates if c.year is None), None
    )


def upsert_media_item(session: Session, data: dict) -> MediaItem:
    existing = _find_existing(session, data)

    if existing:
        if existing.year is None and data.get("year") is not None:
            existing.year = data["year"]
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
        year=data.get("year"),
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
