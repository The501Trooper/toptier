from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from sqlmodel import Session

from app.collection_items import get_or_create_collection_item
from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app.ingestion.connectors import (
    PlexNotConnectedError,
    SteamNotConnectedError,
    run_plex_import,
    run_plex_sync,
    run_steam_import,
    run_steam_sync,
    run_trakt_import,
)
from app.ingestion.steam_client import SteamProfilePrivateError
from app.ingestion.enrichment import enrich_missing_metadata_batch
from app.ingestion.file_parser import parse_json_list, parse_txt_list, parse_yaml_list
from app.ingestion.upsert import upsert_media_item
from app.models import MediaSource, User
from app.schemas import IngestRequest, MediaItemRead, PlexImportRequest, SteamImportRequest, SyncResult
from app.security import get_current_user

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.post("/plex", response_model=list[MediaItemRead])
def ingest_plex(
    body: PlexImportRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, body.collection_id)
    try:
        return run_plex_import(
            session, user, body.section_keys, body.collection_id, skip_unwatched=body.skip_unwatched
        )
    except PlexNotConnectedError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/steam", response_model=list[MediaItemRead])
def ingest_steam(
    body: SteamImportRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, body.collection_id)
    try:
        return run_steam_import(
            session,
            user,
            body.collection_id,
            min_playtime_minutes=body.min_playtime_minutes,
            enrich_summaries=body.enrich_summaries,
            skip_unplayed=body.skip_unplayed,
        )
    except SteamNotConnectedError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except SteamProfilePrivateError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/trakt", response_model=list[MediaItemRead])
def ingest_trakt(body: IngestRequest, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    get_owned_collection_or_404(session, user.id, body.collection_id)
    return run_trakt_import(session, body.collection_id)


@router.post("/file")
async def ingest_file(
    file: UploadFile,
    collection_id: int = Form(...),
    default_media_type: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = get_owned_collection_or_404(session, user.id, collection_id)
    raw = await file.read()
    filename = (file.filename or "").lower()

    if filename.endswith(".json"):
        rows, errors = parse_json_list(raw)
    elif filename.endswith(".yaml") or filename.endswith(".yml"):
        rows, errors = parse_yaml_list(raw)
    elif filename.endswith(".txt"):
        rows, errors = parse_txt_list(raw, default_media_type)
    else:
        raise HTTPException(status_code=400, detail="Unsupported file type. Use .json, .yaml, or .txt")

    items = [
        upsert_media_item(session, {
            "title": row["title"], "media_type": row["media_type"], "tags": row["tags"], "year": row["year"],
            "source": MediaSource.file_import, "summary": None, "poster_url": None, "external_ids": None,
        })
        for row in rows
    ]
    enrich_missing_metadata_batch(session, items)
    for item in items:
        if item.media_type == collection.media_type:
            get_or_create_collection_item(session, collection_id, item.id)

    return {"imported": [item.id for item in items], "errors": errors}


@router.post("/plex/sync", response_model=SyncResult)
def sync_plex(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    """Bring back skipped titles Plex now says have been watched."""
    try:
        return SyncResult(unskipped=run_plex_sync(session, user))
    except PlexNotConnectedError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/steam/sync", response_model=SyncResult)
def sync_steam(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    """Bring back skipped games Steam now shows playtime for."""
    try:
        return SyncResult(unskipped=run_steam_sync(session, user))
    except (SteamNotConnectedError, SteamProfilePrivateError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
