from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app.leaderboard import build_leaderboard, move_entry, unpin_entry
from app.models import User
from app.schemas import LeaderboardMove, LeaderboardRead, LeaderboardUnpin
from app.security import get_current_user

router = APIRouter(prefix="/api/leaderboard", tags=["leaderboard"])


@router.get("", response_model=LeaderboardRead)
def get_leaderboard(
    collection_id: int,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, collection_id)
    return build_leaderboard(session, collection_id, tag)


@router.post("/move", response_model=LeaderboardRead)
def move(
    body: LeaderboardMove,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Move a title by hand to a place in the current view; returns the updated leaderboard."""
    get_owned_collection_or_404(session, user.id, body.collection_id)
    move_entry(session, body.collection_id, body.media_item_id, body.position, body.tag)
    return build_leaderboard(session, body.collection_id, body.tag)


@router.post("/unpin", response_model=LeaderboardRead)
def unpin(
    body: LeaderboardUnpin,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Return a moved title to wherever the algorithm places it."""
    get_owned_collection_or_404(session, user.id, body.collection_id)
    unpin_entry(session, body.collection_id, body.media_item_id)
    return build_leaderboard(session, body.collection_id, body.tag)
