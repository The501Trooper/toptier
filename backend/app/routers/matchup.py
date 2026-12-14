from typing import Union

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.collection_items import get_or_create_collection_item
from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app.elo import apply_match_result
from app.models import ActiveSession, CollectionItem, MediaItem, User
from app.pairing import NoEligibleItemsError, select_matchup, select_opponent
from app.schemas import MatchupRead, MatchupResultNotExperienced, MatchupResultWinner, MediaItemRead
from app.security import get_current_user

router = APIRouter(prefix="/api/matchup", tags=["matchup"])


def _find_session(session: Session, user_id: int, collection_id: int) -> ActiveSession | None:
    return session.exec(
        select(ActiveSession).where(
            ActiveSession.user_id == user_id, ActiveSession.collection_id == collection_id
        )
    ).first()


def _get_or_create_session(session: Session, user_id: int, collection_id: int) -> ActiveSession:
    active = _find_session(session, user_id, collection_id)
    if active is not None:
        return active
    active = ActiveSession(user_id=user_id, collection_id=collection_id)
    session.add(active)
    try:
        session.commit()
    except IntegrityError:
        # A concurrent first request (a second tab) inserted the row between
        # our lookup and our insert. Use theirs rather than failing.
        session.rollback()
        return _find_session(session, user_id, collection_id)
    session.refresh(active)
    return active


@router.get("", response_model=MatchupRead)
def get_matchup(
    collection_id: int,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, collection_id)
    active = _get_or_create_session(session, user.id, collection_id)

    if active.tag_filter != tag:
        active.tag_filter = tag
        active.current_pair_item_ids = None
        # The remembered pair was drawn under the old filter; restoring it
        # would put titles on screen the new filter excludes.
        active.last_result = None

    if not active.current_pair_item_ids:
        try:
            item_a_id, item_b_id = select_matchup(session, collection_id, tag)
        except NoEligibleItemsError as exc:
            session.add(active)
            session.commit()
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        active.current_pair_item_ids = [item_a_id, item_b_id]

    session.add(active)
    session.commit()
    session.refresh(active)

    db_items = [session.get(MediaItem, item_id) for item_id in active.current_pair_item_ids]
    items = [MediaItemRead.model_validate(item, from_attributes=True) for item in db_items]
    return MatchupRead(
        collection_id=collection_id, tag_filter=tag, items=items, can_undo=active.last_result is not None
    )


def _snapshot(stats: CollectionItem) -> dict:
    return {
        "media_item_id": stats.media_item_id,
        "elo_rating": stats.elo_rating,
        "match_count": stats.match_count,
        "not_experienced": stats.not_experienced,
    }


@router.post("/result")
def submit_matchup_result(
    collection_id: int,
    data: Union[MatchupResultWinner, MatchupResultNotExperienced],
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, collection_id)
    active = _get_or_create_session(session, user.id, collection_id)
    current_pair = set(active.current_pair_item_ids or [])

    if data.result == "winner":
        if {data.winner_id, data.loser_id} != current_pair:
            raise HTTPException(status_code=400, detail="Pair does not match the active matchup")
        winner_stats = get_or_create_collection_item(session, collection_id, data.winner_id)
        loser_stats = get_or_create_collection_item(session, collection_id, data.loser_id)
        active.last_result = {
            "pair": list(active.current_pair_item_ids),
            "stats": [_snapshot(winner_stats), _snapshot(loser_stats)],
        }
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
        active.current_pair_item_ids = None
    else:
        if data.item_id not in current_pair:
            raise HTTPException(status_code=400, detail="Item is not part of the active matchup")
        stats = get_or_create_collection_item(session, collection_id, data.item_id)
        active.last_result = {
            "pair": list(active.current_pair_item_ids),
            "stats": [_snapshot(stats)],
        }
        stats.not_experienced = True
        session.add(stats)
        session.flush()

        # Only the rejected title is replaced. Discarding the pair would
        # re-draw both, moving the card the user was still weighing.
        ordered = list(active.current_pair_item_ids or [])
        kept_id = next((i for i in ordered if i != data.item_id), None)
        try:
            if kept_id is None:
                raise NoEligibleItemsError("No surviving item to keep")
            opponent_id = select_opponent(session, collection_id, active.tag_filter, kept_id)
            active.current_pair_item_ids = (
                [kept_id, opponent_id] if ordered.index(kept_id) == 0 else [opponent_id, kept_id]
            )
        except NoEligibleItemsError:
            # Nothing left to pair it with; the next GET reports that properly.
            active.current_pair_item_ids = None
    session.add(active)
    session.commit()
    return {"detail": "Recorded"}


@router.post("/undo")
def undo_matchup_result(
    collection_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, collection_id)
    active = _get_or_create_session(session, user.id, collection_id)
    if active.last_result is None:
        raise HTTPException(status_code=409, detail="Nothing to undo")

    for snapshot in active.last_result["stats"]:
        stats = get_or_create_collection_item(session, collection_id, snapshot["media_item_id"])
        stats.elo_rating = snapshot["elo_rating"]
        stats.match_count = snapshot["match_count"]
        stats.not_experienced = snapshot["not_experienced"]
        session.add(stats)
    active.current_pair_item_ids = active.last_result["pair"]
    active.last_result = None
    session.add(active)
    session.commit()
    return {"detail": "Undone"}
