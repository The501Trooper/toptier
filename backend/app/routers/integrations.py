import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.config import get_settings
from app.ingestion import plex_client, steam_client
from app.models import PlexConnection, SteamConnection, User
from app.schemas import (
    PlexConnectionCreate,
    PlexConnectionRead,
    PlexSectionRead,
    SteamConnectionCreate,
    SteamConnectionRead,
)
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


def _get_steam_connection(session: Session, user: User) -> SteamConnection | None:
    return session.exec(select(SteamConnection).where(SteamConnection.user_id == user.id)).first()


@router.post("/steam/connection", response_model=SteamConnectionRead)
def connect_steam(
    body: SteamConnectionCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    api_key = body.api_key or get_settings().steam_api_key
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail="A Steam API key is required. Enter one here or set STEAM_API_KEY on the server.",
        )

    # Resolve and read the library once up front, so connecting fails now with
    # a clear reason rather than at import time.
    try:
        with httpx.Client() as client:
            steam_id = steam_client.resolve_profile(client, api_key, body.profile)
            steam_client.fetch_owned_games(client, api_key, steam_id)
    except steam_client.SteamProfileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except steam_client.SteamProfilePrivateError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403):
            raise HTTPException(status_code=400, detail="Steam rejected that API key.")
        raise HTTPException(status_code=502, detail="Steam did not respond as expected. Try again.")

    connection = _get_steam_connection(session, user)
    if connection is None:
        connection = SteamConnection(user_id=user.id, steam_id=steam_id, profile_input=body.profile)
    else:
        connection.steam_id = steam_id
        connection.profile_input = body.profile
    # Only persist a key the user actually supplied; otherwise keep falling
    # back to the server's, so rotating it in .env takes effect everywhere.
    connection.api_key = body.api_key or None
    session.add(connection)
    session.commit()

    return SteamConnectionRead(connected=True, steam_id=steam_id, profile_input=body.profile)


@router.get("/steam/connection", response_model=SteamConnectionRead)
def get_steam_connection(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    connection = _get_steam_connection(session, user)
    if connection is None:
        return SteamConnectionRead(connected=False)
    return SteamConnectionRead(
        connected=True, steam_id=connection.steam_id, profile_input=connection.profile_input
    )


@router.delete("/steam/connection")
def disconnect_steam(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    connection = _get_steam_connection(session, user)
    if connection is not None:
        session.delete(connection)
        session.commit()
    return {"detail": "Disconnected"}
