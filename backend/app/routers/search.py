import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app.collections_service import get_owned_collection_or_404
from app.config import get_settings
from app.db import get_session
from app.ingestion.search import SearchProviderUnavailableError, search_titles
from app.models import CollectionItem, MediaItem, User
from app.schemas import SearchResultRead
from app.security import get_current_user

router = APIRouter(prefix="/api/search", tags=["search"])


def _titles_in_collection(session: Session, collection_id: int) -> set[tuple[str, int | None]]:
    rows = session.exec(
        select(MediaItem.title, MediaItem.year)
        .where(CollectionItem.collection_id == collection_id)
        .where(CollectionItem.media_item_id == MediaItem.id)
    ).all()
    return {(title.casefold(), year) for title, year in rows}


def _already_in(existing: set[tuple[str, int | None]], title: str, year: int | None) -> bool:
    # A held title without a year can't be told apart from any same-named
    # result, so it still counts as present.
    key = title.casefold()
    return (key, year) in existing or (key, None) in existing


@router.get("", response_model=list[SearchResultRead])
def search(
    collection_id: int,
    q: str = Query(min_length=1),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    # The collection decides which catalogue to search: an item whose type
    # differs from its collection is created but linked to nothing, so letting
    # the caller pick a type could only produce items the collection refuses.
    collection = get_owned_collection_or_404(session, user.id, collection_id)
    media_type = (
        collection.media_type.value
        if hasattr(collection.media_type, "value")
        else collection.media_type
    )

    settings = get_settings()
    settings_map = {
        "tmdb_api_key": settings.tmdb_api_key,
        "rawg_api_key": settings.rawg_api_key,
    }

    try:
        with httpx.Client() as client:
            results = search_titles(client, media_type, q, settings_map)
    except SearchProviderUnavailableError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    existing = _titles_in_collection(session, collection_id)
    return [
        SearchResultRead(
            title=r["title"],
            year=r["year"],
            summary=r["summary"],
            poster_url=r["poster_url"],
            tags=r["tags"],
            media_type=media_type,
            already_in_collection=_already_in(existing, r["title"], r["year"]),
        )
        for r in results
    ]
