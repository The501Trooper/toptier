from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app.leaderboard import build_leaderboard
from app.models import User
from app.schemas import LeaderboardRead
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
