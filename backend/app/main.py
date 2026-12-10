from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import create_db_and_tables, engine
from app.legacy_migration import (
    migrate_active_session_last_result,
    migrate_active_session_schema,
    migrate_collection_item_manual_rating,
    migrate_collection_parent,
    migrate_media_item_year,
    migrate_strip_plex_tokens,
    migrate_legacy_user_media_stats,
)
from app.routers import (
    auth,
    backup,
    collections,
    export,
    ingest,
    integrations,
    maintenance,
    leaderboard,
    matchup,
    media,
    search,
)

settings = get_settings()
app = FastAPI(title="MediaRanker")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(backup.router)
app.include_router(media.router)
app.include_router(matchup.router)
app.include_router(leaderboard.router)
app.include_router(export.router)
app.include_router(ingest.router)
app.include_router(integrations.router)
app.include_router(collections.router)
app.include_router(search.router)
app.include_router(maintenance.router)


@app.on_event("startup")
def on_startup() -> None:
    if not settings.jwt_secret or settings.jwt_secret == "dev-secret-change-me":
        raise RuntimeError("JWT_SECRET must be set to a non-default value before starting the server")
    migrate_active_session_schema(engine)
    create_db_and_tables()
    migrate_active_session_last_result(engine)
    migrate_collection_parent(engine)
    migrate_collection_item_manual_rating(engine)
    migrate_media_item_year(engine)
    migrate_strip_plex_tokens(engine)
    migrate_legacy_user_media_stats(engine)


@app.get("/api/health")
def health():
    return {"status": "ok"}
