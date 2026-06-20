from typing import Union

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.elo import apply_match_result
from app.models import ActiveSession, MediaItem, MediaType, User
from app.pairing import NoEligibleItemsError, select_matchup
from app.schemas import MatchupRead, MatchupResultNotExperienced, MatchupResultWinner, MediaItemRead
from app.security import get_current_user
from app.stats import get_or_create_stats

router = APIRouter(prefix="/api/matchup", tags=["matchup"])


def _get_or_create_session(session: Session, user_id: int) -> ActiveSession:
    active = session.exec(select(ActiveSession).where(ActiveSession.user_id == user_id)).first()
    if active is None:
        active = ActiveSession(user_id=user_id)
        session.add(active)
        session.commit()
        session.refresh(active)
    return active


@router.get("", response_model=MatchupRead)
def get_matchup(
    media_type: MediaType | None = None,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    active = _get_or_create_session(session, user.id)

    filters_changed = active.media_type_filter != media_type or active.tag_filter != tag
    if filters_changed:
        active.media_type_filter = media_type
        active.tag_filter = tag
        active.current_pair_item_ids = None

    if not active.current_pair_item_ids:
        try:
            item_a_id, item_b_id = select_matchup(session, user.id, media_type, tag)
        except NoEligibleItemsError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        active.current_pair_item_ids = [item_a_id, item_b_id]

    session.add(active)
    session.commit()
    session.refresh(active)

    db_items = [session.get(MediaItem, item_id) for item_id in active.current_pair_item_ids]
    items = [MediaItemRead.model_validate(item, from_attributes=True) for item in db_items]
    return MatchupRead(media_type_filter=media_type, tag_filter=tag, items=items)


@router.post("/result")
def submit_matchup_result(
    data: Union[MatchupResultWinner, MatchupResultNotExperienced],
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    active = _get_or_create_session(session, user.id)
    current_pair = set(active.current_pair_item_ids or [])

    if data.result == "winner":
        if {data.winner_id, data.loser_id} != current_pair:
            raise HTTPException(status_code=400, detail="Pair does not match the active matchup")
        winner_stats = get_or_create_stats(session, user.id, data.winner_id)
        loser_stats = get_or_create_stats(session, user.id, data.loser_id)
        new_winner_rating, new_loser_rating = apply_match_result(
            winner_stats.elo_rating,
            winner_stats.match_count,
            loser_stats.elo_rating,
            loser_stats.match_count,
        )
        winner_stats.elo_rating = new_winner_rating
        winner_stats.match_count += 1
        loser_stats.elo_rating = new_loser_rating
        loser_stats.match_count += 1
        session.add(winner_stats)
        session.add(loser_stats)
    else:
        if data.item_id not in current_pair:
            raise HTTPException(status_code=400, detail="Item is not part of the active matchup")
        stats = get_or_create_stats(session, user.id, data.item_id)
        stats.not_experienced = True
        session.add(stats)

    active.current_pair_item_ids = None
    session.add(active)
    session.commit()
    return {"detail": "Recorded"}
