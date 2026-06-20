from fastapi import APIRouter, Depends, Response
from sqlmodel import Session

from app.db import get_session
from app.export import to_json, to_markdown
from app.leaderboard import build_leaderboard
from app.models import MediaType, User
from app.security import get_current_user

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("")
def export_leaderboard(
    format: str = "json",
    media_type: MediaType | None = None,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    leaderboard = build_leaderboard(session, user.id, media_type, tag)
    if format == "markdown":
        return Response(content=to_markdown(leaderboard), media_type="text/markdown")
    return Response(content=to_json(leaderboard), media_type="application/json")
