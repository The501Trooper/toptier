from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.leaderboard import build_leaderboard
from app.models import MediaType, User
from app.schemas import LeaderboardRead
from app.security import get_current_user

router = APIRouter(prefix="/api/leaderboard", tags=["leaderboard"])


@router.get("", response_model=LeaderboardRead)
def get_leaderboard(
    media_type: MediaType | None = None,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return build_leaderboard(session, user.id, media_type, tag)
