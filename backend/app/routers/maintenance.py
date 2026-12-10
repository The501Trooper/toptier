from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app import posters
from app.db import get_session
from app.models import MediaItem, User
from app.security import get_current_user

# The poster cache is shared by every account on the server. Clearing it
# loses nothing that can't be fetched again, so any signed-in user may.
router = APIRouter(prefix="/api/maintenance", tags=["maintenance"])


@router.get("/poster-cache")
def poster_cache_stats(user: User = Depends(get_current_user)):
    return posters.cache_stats()


@router.post("/poster-cache/prune")
def prune_poster_cache(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    """Remove cached posters no title uses any more."""
    current = dict(session.exec(select(MediaItem.id, MediaItem.poster_url)).all())
    return posters.prune_cache(current)


@router.post("/poster-cache/clear")
def clear_poster_cache(user: User = Depends(get_current_user)):
    """Remove every cached poster; each is fetched again the next time it's shown."""
    return posters.clear_cache()
