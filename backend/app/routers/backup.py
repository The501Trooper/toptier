import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlmodel import Session

from app.backup import build_backup, parse_backup, restore_backup
from app.db import get_session
from app.models import User
from app.security import get_current_user

router = APIRouter(prefix="/api/backup", tags=["backup"])

# Generous for a ranking library (tens of thousands of titles) while still
# refusing to read an arbitrarily large upload into memory.
MAX_BACKUP_BYTES = 50 * 1024 * 1024


@router.get("")
def download_backup(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    filename = f"mediaranker-backup-{user.username}-{datetime.now(UTC):%Y-%m-%d}.json"
    return JSONResponse(
        content=build_backup(session, user.id),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/restore")
async def upload_backup(
    file: UploadFile,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    raw = await file.read(MAX_BACKUP_BYTES + 1)
    if len(raw) > MAX_BACKUP_BYTES:
        raise HTTPException(status_code=413, detail="The backup file is too large")
    try:
        data = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail="This file is not a MediaRanker backup") from exc
    return restore_backup(session, user.id, parse_backup(data))
