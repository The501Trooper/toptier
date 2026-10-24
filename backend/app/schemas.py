from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models import MediaSource, MediaType


class UserCreate(BaseModel):
    username: str
    password: str


class UserRead(BaseModel):
    id: int
    username: str
    created_at: datetime


class MediaItemCreate(BaseModel):
    title: str
    media_type: MediaType
    collection_id: int
    tags: list[str] = []
    poster_url: str | None = None
    summary: str | None = None


class MediaItemRead(BaseModel):
    id: int
    title: str
    media_type: MediaType
    poster_url: str | None
    summary: str | None
    source: MediaSource
    tags: list[str]
    created_at: datetime


class CollectionCreate(BaseModel):
    name: str
    media_type: MediaType


class CollectionUpdate(BaseModel):
    name: str


class CollectionRead(BaseModel):
    id: int
    name: str
    media_type: MediaType
    item_count: int
    created_at: datetime
    parent_id: int | None = None


class SubCollectionCreate(BaseModel):
    name: str
    media_item_ids: list[int] = Field(min_length=1)
    # Start every rating over instead of carrying the parent's across.
    fresh: bool = False


class SubCollectionAdd(BaseModel):
    media_item_ids: list[int] = Field(min_length=1)


class PlexConnectionCreate(BaseModel):
    server_url: str
    token: str


class PlexConnectionRead(BaseModel):
    connected: bool
    server_url: str | None = None


class PlexSectionRead(BaseModel):
    key: str
    title: str
    type: str


class IngestRequest(BaseModel):
    collection_id: int


class PlexImportRequest(BaseModel):
    section_keys: list[str]
    collection_id: int


class MediaStatsUpdate(BaseModel):
    not_experienced: bool | None = None


class MediaStatsRead(BaseModel):
    collection_id: int
    media_item_id: int
    elo_rating: float
    match_count: int
    not_experienced: bool


class MatchupRead(BaseModel):
    collection_id: int
    tag_filter: str | None
    items: list[MediaItemRead]
    can_undo: bool = False


class MatchupResultWinner(BaseModel):
    result: Literal["winner"]
    winner_id: int
    loser_id: int


class MatchupResultNotExperienced(BaseModel):
    result: Literal["not_experienced"]
    item_id: int


class LeaderboardEntry(BaseModel):
    id: int
    title: str
    media_type: MediaType
    poster_url: str | None
    elo_rating: float
    match_count: int
    tier: str
    tags: list[str]


class LeaderboardRead(BaseModel):
    ranked: list[LeaderboardEntry]
    not_experienced: list[LeaderboardEntry]


class SteamConnectionCreate(BaseModel):
    profile: str
    api_key: str | None = None


class SteamConnectionRead(BaseModel):
    connected: bool
    steam_id: str | None = None
    profile_input: str | None = None


class SteamImportRequest(BaseModel):
    collection_id: int
    min_playtime_minutes: int = 0
    enrich_summaries: bool = False


class SearchResultRead(BaseModel):
    title: str
    year: int | None = None
    summary: str | None = None
    poster_url: str | None = None
    tags: list[str] = []
    media_type: MediaType
    already_in_collection: bool = False
