from fastapi import APIRouter, Depends, Response
from sqlmodel import Session

from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app.export import to_json, to_markdown
from app.leaderboard import build_leaderboard
from app.models import User
from app.security import get_current_user

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("")
def export_leaderboard(
    collection_id: int,
    format: str = "json",
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, collection_id)
    leaderboard = build_leaderboard(session, collection_id, tag)
    if format == "markdown":
        return Response(content=to_markdown(leaderboard), media_type="text/markdown")
    return Response(content=to_json(leaderboard), media_type="application/json")
