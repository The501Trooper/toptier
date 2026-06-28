import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.ingestion import plex_client
from app.models import PlexConnection, User
from app.schemas import PlexConnectionCreate, PlexConnectionRead, PlexSectionRead
from app.security import get_current_user

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


def _get_connection(session: Session, user: User) -> PlexConnection | None:
    return session.exec(select(PlexConnection).where(PlexConnection.user_id == user.id)).first()


@router.post("/plex/connection", response_model=PlexConnectionRead)
def connect_plex(
    body: PlexConnectionCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    with httpx.Client() as client:
        if not plex_client.verify_connection(client, body.server_url, body.token):
            raise HTTPException(status_code=400, detail="Could not connect to Plex server with the given URL/token")

    connection = _get_connection(session, user)
    if connection is None:
        connection = PlexConnection(user_id=user.id, server_url=body.server_url, token=body.token)
    else:
        connection.server_url = body.server_url
        connection.token = body.token
    session.add(connection)
    session.commit()

    return PlexConnectionRead(connected=True, server_url=connection.server_url)


@router.get("/plex/connection", response_model=PlexConnectionRead)
def get_plex_connection(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    connection = _get_connection(session, user)
    if connection is None:
        return PlexConnectionRead(connected=False, server_url=None)
    return PlexConnectionRead(connected=True, server_url=connection.server_url)


@router.delete("/plex/connection")
def disconnect_plex(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    connection = _get_connection(session, user)
    if connection is not None:
        session.delete(connection)
        session.commit()
    return {"connected": False}


@router.get("/plex/sections", response_model=list[PlexSectionRead])
def list_plex_sections(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    connection = _get_connection(session, user)
    if connection is None:
        raise HTTPException(status_code=400, detail="No Plex connection saved for this user")

    with httpx.Client() as client:
        return plex_client.list_sections(client, connection.server_url, connection.token)
