"""A user's collections and rankings, as one file they can keep and restore.

The backup holds what only the user created: their collections, how those
nest, and every rating. Each title's catalog entry travels with it, so a
backup restores onto a fresh install. Integration connections are left out:
they hold access tokens, and a backup file is the kind of thing that gets
copied around.
"""

from datetime import UTC, datetime

from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlmodel import Session, select

from app.models import Collection, CollectionItem, MediaItem, MediaSource, MediaType

BACKUP_FORMAT = "toptier-backup"
# The app was called MediaRanker before; backups downloaded then still restore.
ACCEPTED_FORMATS = {BACKUP_FORMAT, "mediaranker-backup"}
BACKUP_VERSION = 1


class BackupMedia(BaseModel):
    title: str
    media_type: MediaType
    year: int | None = None
    source: MediaSource
    poster_url: str | None = None
    summary: str | None = None
    tags: list[str] = []
    external_ids: dict | None = None


class BackupItem(BaseModel):
    media: BackupMedia
    elo_rating: float = 1500.0
    match_count: int = Field(default=0, ge=0)
    not_experienced: bool = False
    manual_rating: float | None = None


class BackupCollection(BaseModel):
    # The collection's id at export time. It means nothing on restore except
    # as the thing parent_key points at.
    key: int
    name: str
    media_type: MediaType
    parent_key: int | None = None
    created_at: datetime | None = None
    items: list[BackupItem] = []


class Backup(BaseModel):
    format: str
    version: int
    exported_at: datetime | None = None
    collections: list[BackupCollection]


def build_backup(session: Session, user_id: int) -> dict:
    collections = session.exec(
        select(Collection).where(Collection.user_id == user_id).order_by(Collection.id)
    ).all()
    out = []
    for collection in collections:
        rows = session.exec(
            select(CollectionItem, MediaItem)
            .where(CollectionItem.collection_id == collection.id)
            .where(CollectionItem.media_item_id == MediaItem.id)
            .order_by(CollectionItem.elo_rating.desc())
        ).all()
        out.append(
            BackupCollection(
                key=collection.id,
                name=collection.name,
                media_type=collection.media_type,
                parent_key=collection.parent_id,
                created_at=collection.created_at,
                items=[
                    BackupItem(
                        media=BackupMedia.model_validate(item, from_attributes=True),
                        elo_rating=stats.elo_rating,
                        match_count=stats.match_count,
                        not_experienced=stats.not_experienced,
                        manual_rating=stats.manual_rating,
                    )
                    for stats, item in rows
                ],
            )
        )
    backup = Backup(format=BACKUP_FORMAT, version=BACKUP_VERSION, exported_at=datetime.now(UTC), collections=out)
    return backup.model_dump(mode="json")


def parse_backup(raw: object) -> Backup:
    if not isinstance(raw, dict) or raw.get("format") not in ACCEPTED_FORMATS:
        raise HTTPException(status_code=400, detail="This file is not a TopTier backup")
    if raw.get("version") != BACKUP_VERSION:
        raise HTTPException(status_code=400, detail=f"Unsupported backup version: {raw.get('version')}")
    try:
        return Backup.model_validate(raw)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail="The backup file is damaged or incomplete") from exc


def _parents_first(collections: list[BackupCollection]) -> list[BackupCollection]:
    """Order collections so each comes after its parent; cycles are broken."""
    by_key = {c.key: c for c in collections}
    ordered: list[BackupCollection] = []
    placed: set[int] = set()
    visiting: set[int] = set()

    def place(c: BackupCollection) -> None:
        if c.key in placed or c.key in visiting:
            return
        visiting.add(c.key)
        if c.parent_key in by_key:
            place(by_key[c.parent_key])
        visiting.discard(c.key)
        placed.add(c.key)
        ordered.append(c)

    for c in collections:
        place(c)
    return ordered


def _unique_name(name: str, media_type: MediaType, taken: set[tuple[str, MediaType]]) -> str:
    """A restored collection never shares a name with one already there, so
    the user can tell the copies apart and delete whichever they don't want."""
    candidate = name
    suffix = 1
    while (candidate, media_type) in taken:
        candidate = f"{name} (restored)" if suffix == 1 else f"{name} (restored {suffix})"
        suffix += 1
    taken.add((candidate, media_type))
    return candidate


def _find_or_create_media(session: Session, media: BackupMedia) -> MediaItem:
    # Matched the way imports match, so a title restored next to its own
    # original shares the one catalog entry. An existing entry is reused
    # untouched: a restore must not rewrite metadata other collections show.
    existing = session.exec(
        select(MediaItem).where(
            MediaItem.title == media.title,
            MediaItem.media_type == media.media_type,
            MediaItem.source == media.source,
            MediaItem.year == media.year if media.year is not None else MediaItem.year.is_(None),
        )
    ).first()
    if existing is not None:
        return existing
    item = MediaItem(**media.model_dump())
    session.add(item)
    session.flush()
    return item


def restore_backup(session: Session, user_id: int, backup: Backup) -> dict:
    """Add the backup's collections alongside the user's own; return counts.

    Nothing existing is overwritten or merged into, so a restore can always be
    undone by deleting what it added. Everything happens in one transaction:
    a file that fails halfway leaves no partial collections behind.
    """
    taken = {
        (c.name, c.media_type)
        for c in session.exec(select(Collection).where(Collection.user_id == user_id)).all()
    }
    new_ids: dict[int, int] = {}
    item_count = 0
    try:
        for entry in _parents_first(backup.collections):
            collection = Collection(
                user_id=user_id,
                name=_unique_name(entry.name, entry.media_type, taken),
                media_type=entry.media_type,
                parent_id=new_ids.get(entry.parent_key),
            )
            session.add(collection)
            session.flush()
            new_ids[entry.key] = collection.id

            seen: set[int] = set()
            for backup_item in entry.items:
                media = _find_or_create_media(session, backup_item.media)
                if media.id in seen:
                    continue
                seen.add(media.id)
                session.add(
                    CollectionItem(
                        collection_id=collection.id,
                        media_item_id=media.id,
                        elo_rating=backup_item.elo_rating,
                        match_count=backup_item.match_count,
                        not_experienced=backup_item.not_experienced,
                        manual_rating=backup_item.manual_rating,
                    )
                )
                item_count += 1
        session.commit()
    except Exception:
        session.rollback()
        raise
    return {"collections": len(new_ids), "items": item_count}
