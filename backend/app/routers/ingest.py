from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.ingestion.connectors import run_plex_import, run_steam_import, run_trakt_import
from app.models import User
from app.schemas import MediaItemRead
from app.security import get_current_user

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.post("/plex", response_model=list[MediaItemRead])
def ingest_plex(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return run_plex_import(session)


@router.post("/steam", response_model=list[MediaItemRead])
def ingest_steam(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return run_steam_import(session)


@router.post("/trakt", response_model=list[MediaItemRead])
def ingest_trakt(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return run_trakt_import(session)
