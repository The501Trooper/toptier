from datetime import UTC, datetime
from enum import Enum
from typing import Optional

from sqlalchemy import Column, JSON, UniqueConstraint
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    """Timezone-aware now. SQLModel 0.0.50+ refuses naive datetimes; SQLite
    still stores the value as UTC without an offset, as before."""
    return datetime.now(UTC)


class MediaType(str, Enum):
    movie = "movie"
    tv = "tv"
    game = "game"
    book = "book"


class MediaSource(str, Enum):
    manual = "manual"
    plex = "plex"
    steam = "steam"
    trakt = "trakt"
    file_import = "file_import"


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    password_hash: str
    created_at: datetime = Field(default_factory=utcnow)


class MediaItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(index=True)
    media_type: MediaType = Field(index=True)
    # Release year. Part of a title's identity: remakes and same-named films
    # ("Dune", 1984 and 2021) are otherwise indistinguishable.
    year: Optional[int] = Field(default=None, index=True)
    poster_url: Optional[str] = None
    summary: Optional[str] = None
    source: MediaSource
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    external_ids: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utcnow)


class Collection(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    name: str
    media_type: MediaType = Field(index=True)
    # Set on a sub-collection: one built from a subset of another collection's
    # titles, whose order can later be merged back into that parent.
    parent_id: Optional[int] = Field(default=None, foreign_key="collection.id", index=True)
    created_at: datetime = Field(default_factory=utcnow)


class CollectionItem(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("collection_id", "media_item_id", name="uq_collection_media"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    collection_id: int = Field(foreign_key="collection.id", index=True)
    media_item_id: int = Field(foreign_key="mediaitem.id", index=True)
    elo_rating: float = Field(default=1500.0)
    match_count: int = Field(default=0)
    not_experienced: bool = Field(default=False)
    # Set when the user has moved this title by hand. It decides the title's
    # place and tier on the leaderboard; elo_rating keeps tracking matchups
    # underneath, so the algorithm's view stays visible and can be restored.
    manual_rating: Optional[float] = None

    @property
    def effective_rating(self) -> float:
        return self.manual_rating if self.manual_rating is not None else self.elo_rating


class PlexConnection(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", unique=True, index=True)
    server_url: str
    token: str
    created_at: datetime = Field(default_factory=utcnow)


class SteamConnection(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", unique=True, index=True)
    steam_id: str
    # What the user originally typed, kept so the UI can show the name they
    # recognise rather than a 17-digit number.
    profile_input: Optional[str] = None
    # Optional per-user override; falls back to the server's STEAM_API_KEY.
    api_key: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow)


class ActiveSession(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("user_id", "collection_id", name="uq_active_session_user_collection"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    collection_id: int = Field(foreign_key="collection.id", index=True)
    tag_filter: Optional[str] = None
    current_pair_item_ids: Optional[list[int]] = Field(default=None, sa_column=Column(JSON))
    # The state just before the most recent result: the pair it answered and
    # each touched item's stats. One deep on purpose; it exists to take back a
    # misclick, not to replay a history.
    last_result: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    updated_at: datetime = Field(default_factory=utcnow)
