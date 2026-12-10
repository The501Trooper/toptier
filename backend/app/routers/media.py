from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from app.collection_items import get_or_create_collection_item
from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app import posters
from app.models import MediaItem, MediaSource, MediaType, PlexConnection, User
from app.schemas import MediaItemCreate, MediaItemRead, MediaStatsRead, MediaStatsUpdate
from app.security import get_current_user

router = APIRouter(prefix="/api/media", tags=["media"])


@router.post("", response_model=MediaItemRead, status_code=201)
def create_media_item(
    data: MediaItemCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = get_owned_collection_or_404(session, user.id, data.collection_id)
    if collection.media_type != data.media_type:
        raise HTTPException(status_code=400, detail="Item media_type must match the collection's media_type")

    item = MediaItem(
        title=data.title,
        media_type=data.media_type,
        year=data.year,
        tags=data.tags,
        poster_url=data.poster_url,
        summary=data.summary,
        source=MediaSource.manual,
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    get_or_create_collection_item(session, data.collection_id, item.id)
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
    collection_id: int,
    data: MediaStatsUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    item = session.get(MediaItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Media item not found")
    get_owned_collection_or_404(session, user.id, collection_id)
    stats = get_or_create_collection_item(session, collection_id, item_id)
    if data.not_experienced is not None:
        stats.not_experienced = data.not_experienced
    session.add(stats)
    session.commit()
    session.refresh(stats)
    return stats


# Each version of a poster has its own URL (see posters.public_poster_url),
# so a served copy never goes stale and may be kept indefinitely.
POSTER_CACHE_CONTROL = "private, max-age=31536000, immutable"


@router.get("/{item_id}/poster")
def get_poster(
    item_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    item = session.get(MediaItem, item_id)
    if item is None or not item.poster_url:
        raise HTTPException(status_code=404, detail="No poster")

    cached = posters.find_cached(item.id, item.poster_url)
    if cached is None:
        plex = session.exec(select(PlexConnection).where(PlexConnection.user_id == user.id)).first()
        try:
            body, media_type = posters.fetch_poster(
                item.poster_url,
                plex_server_url=plex.server_url if plex else None,
                plex_token=plex.token if plex else None,
            )
        except posters.PosterUnavailableError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        cached = posters.store(item.id, item.poster_url, body, media_type)

    return FileResponse(
        cached, media_type=posters.media_type_for(cached), headers={"Cache-Control": POSTER_CACHE_CONTROL}
    )
