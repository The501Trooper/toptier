from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.models import MediaItem, MediaSource, MediaType, User
from app.schemas import MediaItemCreate, MediaItemRead, MediaStatsRead, MediaStatsUpdate
from app.security import get_current_user
from app.stats import get_or_create_stats

router = APIRouter(prefix="/api/media", tags=["media"])


@router.post("", response_model=MediaItemRead, status_code=201)
def create_media_item(
    data: MediaItemCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    item = MediaItem(
        title=data.title,
        media_type=data.media_type,
        tags=data.tags,
        poster_url=data.poster_url,
        summary=data.summary,
        source=MediaSource.manual,
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


@router.get("", response_model=list[MediaItemRead])
def list_media_items(
    media_type: MediaType | None = None,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    query = select(MediaItem)
    if media_type:
        query = query.where(MediaItem.media_type == media_type)
    items = session.exec(query).all()
    if tag:
        items = [i for i in items if tag in i.tags]
    return items


@router.get("/{item_id}", response_model=MediaItemRead)
def get_media_item(
    item_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    item = session.get(MediaItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Media item not found")
    return item


@router.patch("/{item_id}/stats", response_model=MediaStatsRead)
def update_media_stats(
    item_id: int,
    data: MediaStatsUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    item = session.get(MediaItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Media item not found")
    stats = get_or_create_stats(session, user.id, item_id)
    if data.not_experienced is not None:
        stats.not_experienced = data.not_experienced
    session.add(stats)
    session.commit()
    session.refresh(stats)
    return stats
