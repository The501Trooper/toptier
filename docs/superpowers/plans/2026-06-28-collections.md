# Collections (Libraries) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the flat shared rating model (`UserMediaStats`) with per-collection ranking pools (`Collection` + `CollectionItem`), so a user can create multiple named, single-medium libraries (e.g. "All Plex Movies", "Top 10") that each rank independently, while sharing the same underlying `MediaItem` catalog.

**Architecture:** Two new tables (`Collection`, `CollectionItem`) replace `UserMediaStats`. Every endpoint that currently reads/writes a rating (matchup, leaderboard, export, media stats, all ingestion routes) gains a required `collection_id`. A one-time startup migration converts any existing `usermediastats` rows into per-medium collections. Frontend gains a Collections view + a collection selector wired into Matchup/Leaderboard/Import.

**Tech Stack:** FastAPI + SQLModel (SQLite, no Alembic — schema managed via `SQLModel.metadata.create_all`), Vue 3 + Pinia.

## Global Constraints

- A collection is single-medium (`media_type` fixed at creation, matches `MediaItem.media_type`).
- Ratings live only on `CollectionItem` — no global Elo pool.
- The same `MediaItem` may belong to multiple collections; each membership has an independent `elo_rating`/`match_count`/`not_experienced`.
- Deleting a collection deletes its `CollectionItem` rows only; `MediaItem` rows are never deleted by this feature.
- Existing `usermediastats` data must migrate automatically with zero manual user action (one collection per distinct `media_type` per user).
- Every new/changed Python module follows existing patterns in this repo: SQLModel for tables, plain functions for services (no classes), FastAPI routers under `app/routers/`, `Depends(get_current_user)` + `Depends(get_session)` on every endpoint.

---

### Task 1: Data model — `Collection`, `CollectionItem`, drop `UserMediaStats`

**Files:**
- Modify: `backend/app/models.py`
- Modify: `backend/tests/test_models.py`

**Interfaces:**
- Produces: `Collection(id, user_id, name, media_type, created_at)`, `CollectionItem(id, collection_id, media_item_id, elo_rating, match_count, not_experienced)` with unique constraint `(collection_id, media_item_id)`. `ActiveSession` now has `collection_id` (FK) instead of `media_type_filter`, unique constraint `(user_id, collection_id)`.

- [ ] **Step 1: Write the failing tests**

Replace `backend/tests/test_models.py` entirely:

```python
import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Collection, CollectionItem, MediaItem, MediaSource, MediaType, User


def test_create_media_item(session):
    item = MediaItem(title="The Matrix", media_type=MediaType.movie, source=MediaSource.manual, tags=["scifi"])
    session.add(item)
    session.commit()
    session.refresh(item)
    assert item.id is not None
    assert item.tags == ["scifi"]


def test_collection_item_unique_constraint(session):
    user = User(username="alice", password_hash="x")
    item = MediaItem(title="X", media_type=MediaType.book, source=MediaSource.manual)
    session.add(user)
    session.add(item)
    session.commit()
    session.refresh(user)
    session.refresh(item)

    collection = Collection(user_id=user.id, name="Books", media_type=MediaType.book)
    session.add(collection)
    session.commit()
    session.refresh(collection)

    session.add(CollectionItem(collection_id=collection.id, media_item_id=item.id))
    session.commit()

    session.add(CollectionItem(collection_id=collection.id, media_item_id=item.id))
    with pytest.raises(IntegrityError):
        session.commit()
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest backend/tests/test_models.py -v`
Expected: FAIL with `ImportError: cannot import name 'Collection'`

- [ ] **Step 3: Update the model**

In `backend/app/models.py`, remove the `UserMediaStats` class entirely, and replace the `ActiveSession` class. Insert the new classes after `MediaItem`:

```python
class Collection(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    name: str
    media_type: MediaType = Field(index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class CollectionItem(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("collection_id", "media_item_id", name="uq_collection_media"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    collection_id: int = Field(foreign_key="collection.id", index=True)
    media_item_id: int = Field(foreign_key="mediaitem.id", index=True)
    elo_rating: float = Field(default=1500.0)
    match_count: int = Field(default=0)
    not_experienced: bool = Field(default=False)
```

Replace the `ActiveSession` class with:

```python
class ActiveSession(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("user_id", "collection_id", name="uq_user_collection_session"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    collection_id: int = Field(foreign_key="collection.id", index=True)
    tag_filter: Optional[str] = None
    current_pair_item_ids: Optional[list[int]] = Field(default=None, sa_column=Column(JSON))
    updated_at: datetime = Field(default_factory=datetime.utcnow)
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest backend/tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/models.py backend/tests/test_models.py
git commit -m "feat: replace UserMediaStats with Collection/CollectionItem model"
```

---

### Task 2: `collection_items.py` service (replaces `stats.py`)

**Files:**
- Create: `backend/app/collection_items.py`
- Delete: `backend/app/stats.py`
- Create: `backend/tests/test_collection_items.py`
- Delete: `backend/tests/test_stats.py` (superseded — its HTTP-level assertions move to Task 4's `test_media.py`)

**Interfaces:**
- Consumes: `CollectionItem` from `backend/app/models.py` (Task 1).
- Produces: `get_or_create_collection_item(session, collection_id, media_item_id) -> CollectionItem`, used by Tasks 4, 5, 6, 7, 9.

- [ ] **Step 1: Write the failing test**

Create `backend/tests/test_collection_items.py`:

```python
from app.collection_items import get_or_create_collection_item
from app.models import Collection, MediaItem, MediaSource, MediaType, User


def test_get_or_create_collection_item_creates_default(session):
    user = User(username="tester", password_hash="x")
    item = MediaItem(title="X", media_type=MediaType.movie, source=MediaSource.manual)
    session.add(user)
    session.add(item)
    session.commit()
    session.refresh(user)
    session.refresh(item)

    collection = Collection(user_id=user.id, name="Movies", media_type=MediaType.movie)
    session.add(collection)
    session.commit()
    session.refresh(collection)

    stats = get_or_create_collection_item(session, collection.id, item.id)
    assert stats.elo_rating == 1500.0
    assert stats.match_count == 0
    assert stats.not_experienced is False

    again = get_or_create_collection_item(session, collection.id, item.id)
    assert again.id == stats.id
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest backend/tests/test_collection_items.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.collection_items'`

- [ ] **Step 3: Implement**

Create `backend/app/collection_items.py`:

```python
from sqlmodel import Session, select

from app.models import CollectionItem


def get_or_create_collection_item(session: Session, collection_id: int, media_item_id: int) -> CollectionItem:
    item = session.exec(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id,
            CollectionItem.media_item_id == media_item_id,
        )
    ).first()
    if item is None:
        item = CollectionItem(collection_id=collection_id, media_item_id=media_item_id)
        session.add(item)
        session.commit()
        session.refresh(item)
    return item
```

Delete `backend/app/stats.py` and `backend/tests/test_stats.py`.

- [ ] **Step 4: Run to verify it passes**

Run: `pytest backend/tests/test_collection_items.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/collection_items.py
git rm backend/app/stats.py backend/tests/test_stats.py
git commit -m "feat: add collection_items service, remove legacy stats module"
```

---

### Task 3: Collections CRUD — service, schemas, router

**Files:**
- Create: `backend/app/collections_service.py`
- Create: `backend/app/routers/collections.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_collections.py`

**Interfaces:**
- Produces: `create_collection`, `get_owned_collection_or_404`, `list_collections_with_counts`, `rename_collection`, `delete_collection` (all in `collections_service.py`) — consumed by Tasks 4, 6, 7, 8.
- Produces: `CollectionCreate`, `CollectionUpdate`, `CollectionRead` schemas.
- Produces: `/api/collections` router (POST, GET, PATCH `/{id}`, DELETE `/{id}`).

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_collections.py`:

```python
def test_create_and_list_collections(auth_client):
    resp = auth_client.post("/api/collections", json={"name": "Movies", "media_type": "movie"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Movies"
    assert body["media_type"] == "movie"
    assert body["item_count"] == 0

    resp = auth_client.get("/api/collections")
    assert resp.status_code == 200
    assert [c["name"] for c in resp.json()] == ["Movies"]


def test_rename_collection(auth_client):
    created = auth_client.post("/api/collections", json={"name": "Movies", "media_type": "movie"}).json()
    resp = auth_client.patch(f"/api/collections/{created['id']}", json={"name": "Top Movies"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Top Movies"


def test_delete_collection(auth_client):
    created = auth_client.post("/api/collections", json={"name": "Movies", "media_type": "movie"}).json()
    resp = auth_client.delete(f"/api/collections/{created['id']}")
    assert resp.status_code == 204
    assert auth_client.get("/api/collections").json() == []


def test_cannot_access_another_users_collection(auth_client, client):
    created = auth_client.post("/api/collections", json={"name": "Movies", "media_type": "movie"}).json()

    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    resp = client.patch(f"/api/collections/{created['id']}", json={"name": "Hijacked"})
    assert resp.status_code == 404


def test_collections_require_auth(client):
    resp = client.get("/api/collections")
    assert resp.status_code == 401
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest backend/tests/test_collections.py -v`
Expected: FAIL with 404 (no `/api/collections` route registered)

- [ ] **Step 3: Implement**

Add to `backend/app/schemas.py` (after `MediaItemRead`):

```python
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
```

Create `backend/app/collections_service.py`:

```python
from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Collection, CollectionItem, MediaType


def create_collection(session: Session, user_id: int, name: str, media_type: MediaType) -> Collection:
    collection = Collection(user_id=user_id, name=name, media_type=media_type)
    session.add(collection)
    session.commit()
    session.refresh(collection)
    return collection


def get_owned_collection_or_404(session: Session, user_id: int, collection_id: int) -> Collection:
    collection = session.get(Collection, collection_id)
    if collection is None or collection.user_id != user_id:
        raise HTTPException(status_code=404, detail="Collection not found")
    return collection


def _item_count(session: Session, collection_id: int) -> int:
    return len(
        session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection_id)).all()
    )


def list_collections_with_counts(session: Session, user_id: int) -> list[tuple[Collection, int]]:
    collections = session.exec(select(Collection).where(Collection.user_id == user_id)).all()
    return [(c, _item_count(session, c.id)) for c in collections]


def rename_collection(session: Session, collection: Collection, name: str) -> Collection:
    collection.name = name
    session.add(collection)
    session.commit()
    session.refresh(collection)
    return collection


def delete_collection(session: Session, session_collection: Collection) -> None:
    items = session.exec(
        select(CollectionItem).where(CollectionItem.collection_id == session_collection.id)
    ).all()
    for item in items:
        session.delete(item)
    session.delete(session_collection)
    session.commit()
```

Create `backend/app/routers/collections.py`:

```python
from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.collections_service import (
    create_collection,
    delete_collection,
    get_owned_collection_or_404,
    list_collections_with_counts,
    rename_collection,
)
from app.db import get_session
from app.models import Collection, User
from app.schemas import CollectionCreate, CollectionRead, CollectionUpdate
from app.security import get_current_user

router = APIRouter(prefix="/api/collections", tags=["collections"])


def _to_read(collection: Collection, item_count: int) -> CollectionRead:
    return CollectionRead(
        id=collection.id,
        name=collection.name,
        media_type=collection.media_type,
        item_count=item_count,
        created_at=collection.created_at,
    )


@router.post("", response_model=CollectionRead, status_code=201)
def create(
    data: CollectionCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = create_collection(session, user.id, data.name, data.media_type)
    return _to_read(collection, 0)


@router.get("", response_model=list[CollectionRead])
def list_all(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return [_to_read(c, count) for c, count in list_collections_with_counts(session, user.id)]


@router.patch("/{collection_id}", response_model=CollectionRead)
def rename(
    collection_id: int,
    data: CollectionUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = get_owned_collection_or_404(session, user.id, collection_id)
    collection = rename_collection(session, collection, data.name)
    counts = dict(list_collections_with_counts(session, user.id))
    return _to_read(collection, counts.get(collection, 0))


@router.delete("/{collection_id}", status_code=204)
def delete(
    collection_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = get_owned_collection_or_404(session, user.id, collection_id)
    delete_collection(session, collection)
```

Note: `dict(list_collections_with_counts(...))` keys on the `Collection` object itself (SQLModel objects are hashable by identity), which works here since `collection` is the same refreshed instance returned by `rename_collection`. Wire the router into `backend/app/main.py` — add `collections` to the import and `app.include_router(...)` block:

```python
from app.routers import auth, collections, export, ingest, integrations, leaderboard, matchup, media
```

and after `app.include_router(integrations.router)`:

```python
app.include_router(collections.router)
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest backend/tests/test_collections.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/collections_service.py backend/app/routers/collections.py backend/app/schemas.py backend/app/main.py backend/tests/test_collections.py
git commit -m "feat: add Collections CRUD endpoints"
```

---

### Task 4: Legacy data migration

**Files:**
- Create: `backend/app/legacy_migration.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_legacy_migration.py`

**Interfaces:**
- Produces: `migrate_legacy_user_media_stats(engine) -> None`, called once at startup after `create_db_and_tables()`.

- [ ] **Step 1: Write the failing test**

Create `backend/tests/test_legacy_migration.py`:

```python
from sqlalchemy import create_engine, inspect, text
from sqlmodel import Session, SQLModel, select

from app.legacy_migration import migrate_legacy_user_media_stats
from app.models import Collection, CollectionItem, MediaItem, MediaSource, MediaType, User


def test_migrate_legacy_user_media_stats_creates_collections(tmp_path):
    db_path = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{db_path}")
    SQLModel.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE usermediastats (id INTEGER PRIMARY KEY, user_id INTEGER, "
                "media_item_id INTEGER, elo_rating FLOAT, match_count INTEGER, not_experienced BOOLEAN)"
            )
        )

    with Session(engine) as session:
        user = User(username="legacy", password_hash="x")
        item = MediaItem(title="Old Movie", media_type=MediaType.movie, source=MediaSource.manual)
        session.add(user)
        session.add(item)
        session.commit()
        session.refresh(user)
        session.refresh(item)
        user_id, item_id = user.id, item.id

    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO usermediastats (user_id, media_item_id, elo_rating, match_count, not_experienced) "
                "VALUES (:user_id, :media_item_id, 1620.0, 4, 0)"
            ),
            {"user_id": user_id, "media_item_id": item_id},
        )

    migrate_legacy_user_media_stats(engine)

    inspector = inspect(engine)
    assert "usermediastats" not in inspector.get_table_names()

    with Session(engine) as session:
        collections = session.exec(select(Collection).where(Collection.user_id == user_id)).all()
        assert len(collections) == 1
        assert collections[0].name == "Movies"
        items = session.exec(
            select(CollectionItem).where(CollectionItem.collection_id == collections[0].id)
        ).all()
        assert len(items) == 1
        assert items[0].elo_rating == 1620.0
        assert items[0].match_count == 4


def test_migrate_is_a_noop_when_no_legacy_table(tmp_path):
    db_path = tmp_path / "fresh.db"
    engine = create_engine(f"sqlite:///{db_path}")
    SQLModel.metadata.create_all(engine)
    migrate_legacy_user_media_stats(engine)  # must not raise
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest backend/tests/test_legacy_migration.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.legacy_migration'`

- [ ] **Step 3: Implement**

Create `backend/app/legacy_migration.py`:

```python
from sqlalchemy import inspect, text
from sqlmodel import Session

from app.models import Collection, CollectionItem, MediaItem


def migrate_legacy_user_media_stats(engine) -> None:
    inspector = inspect(engine)
    if "usermediastats" not in inspector.get_table_names():
        return

    with Session(engine) as session:
        rows = session.exec(
            text("SELECT user_id, media_item_id, elo_rating, match_count, not_experienced FROM usermediastats")
        ).all()

        collection_ids: dict[tuple[int, str], int] = {}
        for user_id, media_item_id, elo_rating, match_count, not_experienced in rows:
            item = session.get(MediaItem, media_item_id)
            if item is None:
                continue
            key = (user_id, item.media_type.value)
            if key not in collection_ids:
                name = item.media_type.value.capitalize() + "s"
                collection = Collection(user_id=user_id, name=name, media_type=item.media_type)
                session.add(collection)
                session.commit()
                session.refresh(collection)
                collection_ids[key] = collection.id

            session.add(
                CollectionItem(
                    collection_id=collection_ids[key],
                    media_item_id=media_item_id,
                    elo_rating=elo_rating,
                    match_count=match_count,
                    not_experienced=bool(not_experienced),
                )
            )
        session.commit()
        session.execute(text("DROP TABLE usermediastats"))
        session.commit()
```

In `backend/app/main.py`, import the engine and migration function, then call it in `on_startup` right after `create_db_and_tables()`:

```python
from app.db import create_db_and_tables, engine
from app.legacy_migration import migrate_legacy_user_media_stats
```

```python
@app.on_event("startup")
def on_startup() -> None:
    if not settings.jwt_secret or settings.jwt_secret == "dev-secret-change-me":
        raise RuntimeError("JWT_SECRET must be set to a non-default value before starting the server")
    create_db_and_tables()
    migrate_legacy_user_media_stats(engine)
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest backend/tests/test_legacy_migration.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/legacy_migration.py backend/app/main.py backend/tests/test_legacy_migration.py
git commit -m "feat: auto-migrate legacy UserMediaStats rows into per-medium collections"
```

---

### Task 5: `conftest.py` collection helper fixture

**Files:**
- Modify: `backend/tests/conftest.py`

This fixture is used by every remaining test task, so it lands before them.

- [ ] **Step 1: Add the fixture**

Append to `backend/tests/conftest.py`:

```python
@pytest.fixture(name="make_collection")
def make_collection_fixture(auth_client):
    def _make(name: str, media_type: str):
        resp = auth_client.post("/api/collections", json={"name": name, "media_type": media_type})
        return resp.json()["id"]

    return _make
```

- [ ] **Step 2: Run full suite to confirm nothing broke yet**

Run: `pytest backend/tests -v`
Expected: same pass/fail set as before this change (fixture addition is inert until used)

- [ ] **Step 3: Commit**

```bash
git add backend/tests/conftest.py
git commit -m "test: add make_collection fixture for collection-scoped tests"
```

---

### Task 6: `MediaItemCreate` requires a target collection; stats endpoint becomes collection-scoped

**Files:**
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/routers/media.py`
- Modify: `backend/tests/test_media.py`

**Interfaces:**
- Consumes: `get_owned_collection_or_404` (Task 3), `get_or_create_collection_item` (Task 2).
- Produces: `MediaItemCreate.collection_id: int` (consumed by Task 9's ingest endpoints' manual-add path is unaffected — ingest endpoints get their own `collection_id` in Task 9).

- [ ] **Step 1: Write the failing tests**

Replace `backend/tests/test_media.py`:

```python
def test_create_and_get_media_item(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    resp = auth_client.post(
        "/api/media",
        json={"title": "The Matrix", "media_type": "movie", "tags": ["scifi", "action"], "collection_id": collection_id},
    )
    assert resp.status_code == 201
    item_id = resp.json()["id"]
    assert resp.json()["source"] == "manual"

    resp = auth_client.get(f"/api/media/{item_id}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "The Matrix"

    collection = auth_client.get("/api/collections").json()[0]
    assert collection["item_count"] == 1


def test_create_media_item_rejects_mismatched_media_type(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    resp = auth_client.post(
        "/api/media",
        json={"title": "A Game", "media_type": "game", "tags": [], "collection_id": collection_id},
    )
    assert resp.status_code == 400


def test_list_filters_by_media_type_and_tag(auth_client, make_collection):
    movies = make_collection("Movies", "movie")
    games = make_collection("Games", "game")
    auth_client.post("/api/media", json={"title": "Movie A", "media_type": "movie", "tags": ["scifi"], "collection_id": movies})
    auth_client.post("/api/media", json={"title": "Game A", "media_type": "game", "tags": ["rpg"], "collection_id": games})

    resp = auth_client.get("/api/media", params={"media_type": "movie"})
    titles = [i["title"] for i in resp.json()]
    assert "Movie A" in titles
    assert "Game A" not in titles

    resp = auth_client.get("/api/media", params={"tag": "rpg"})
    titles = [i["title"] for i in resp.json()]
    assert titles == ["Game A"]


def test_get_missing_item_404(auth_client):
    resp = auth_client.get("/api/media/9999")
    assert resp.status_code == 404


def test_media_requires_auth(client):
    resp = client.get("/api/media")
    assert resp.status_code == 401


def test_patch_stats_marks_not_experienced(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    resp = auth_client.post("/api/media", json={"title": "Y", "media_type": "book", "tags": [], "collection_id": collection_id})
    item_id = resp.json()["id"]

    resp = auth_client.patch(f"/api/media/{item_id}/stats", params={"collection_id": collection_id}, json={"not_experienced": True})
    assert resp.status_code == 200
    assert resp.json()["not_experienced"] is True

    resp = auth_client.patch(f"/api/media/{item_id}/stats", params={"collection_id": collection_id}, json={"not_experienced": False})
    assert resp.json()["not_experienced"] is False


def test_patch_stats_rejects_unowned_collection(auth_client, client, make_collection):
    collection_id = make_collection("Books", "book")
    resp = auth_client.post("/api/media", json={"title": "Y", "media_type": "book", "tags": [], "collection_id": collection_id})
    item_id = resp.json()["id"]

    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    resp = client.patch(f"/api/media/{item_id}/stats", params={"collection_id": collection_id}, json={"not_experienced": True})
    assert resp.status_code == 404
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest backend/tests/test_media.py -v`
Expected: FAIL — `collection_id` not accepted by `MediaItemCreate`, `422 Unprocessable Entity`

- [ ] **Step 3: Implement**

In `backend/app/schemas.py`, change `MediaItemCreate`:

```python
class MediaItemCreate(BaseModel):
    title: str
    media_type: MediaType
    collection_id: int
    tags: list[str] = []
    poster_url: str | None = None
    summary: str | None = None
```

Add `collection_id: int` to `MediaStatsRead`:

```python
class MediaStatsRead(BaseModel):
    collection_id: int
    media_item_id: int
    elo_rating: float
    match_count: int
    not_experienced: bool
```

Replace `backend/app/routers/media.py`:

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.collection_items import get_or_create_collection_item
from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app.models import MediaItem, MediaSource, MediaType, User
from app.schemas import MediaItemCreate, MediaItemRead, MediaStatsRead, MediaStatsUpdate
from app.security import get_current_user

router = APIRouter(prefix="/api/media", tags=["media"])


@router.post("", response_model=MediaItemRead, status_code=201)
def create_media_item(
    data: MediaItemCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    collection = get_owned_collection_or_404(session, user.id, data.collection_id)
    if collection.media_type != data.media_type:
        raise HTTPException(status_code=400, detail="Item media_type must match the collection's media_type")

    item = MediaItem(
        title=data.title,
        media_type=data.media_type,
        tags=data.tags,
        poster_url=data.poster_url,
        summary=data.summary,
        source=MediaSource.manual,
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    get_or_create_collection_item(session, data.collection_id, item.id)
    return item


@router.get("", response_model=list[MediaItemRead])
def list_media_items(
    media_type: MediaType | None = None,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    query = select(MediaItem)
    if media_type:
        query = query.where(MediaItem.media_type == media_type)
    items = session.exec(query).all()
    if tag:
        items = [i for i in items if tag in i.tags]
    return items


@router.get("/{item_id}", response_model=MediaItemRead)
def get_media_item(
    item_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    item = session.get(MediaItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Media item not found")
    return item


@router.patch("/{item_id}/stats", response_model=MediaStatsRead)
def update_media_stats(
    item_id: int,
    collection_id: int,
    data: MediaStatsUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    item = session.get(MediaItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Media item not found")
    get_owned_collection_or_404(session, user.id, collection_id)
    stats = get_or_create_collection_item(session, collection_id, item_id)
    if data.not_experienced is not None:
        stats.not_experienced = data.not_experienced
    session.add(stats)
    session.commit()
    session.refresh(stats)
    return stats
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest backend/tests/test_media.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/schemas.py backend/app/routers/media.py backend/tests/test_media.py
git commit -m "feat: require a target collection when creating/rating media items"
```

---

### Task 7: Collection-scoped pairing

**Files:**
- Modify: `backend/app/pairing.py`
- Modify: `backend/tests/test_pairing.py`

**Interfaces:**
- Consumes: `CollectionItem`, `MediaItem` models; `get_or_create_collection_item` is no longer needed here — membership in a collection IS a `CollectionItem` row, created at import/add time (Tasks 6, 9).
- Produces: `select_matchup(session, collection_id, tag) -> tuple[int, int]` — consumed by Task 8.

- [ ] **Step 1: Write the failing tests**

Replace `backend/tests/test_pairing.py`:

```python
import pytest

from app.collection_items import get_or_create_collection_item
from app.models import Collection, MediaItem, MediaSource, MediaType, User
from app.pairing import NoEligibleItemsError, select_matchup


def make_collection_with_items(session, titles, media_type=MediaType.movie):
    user = User(username=f"u{id(titles)}", password_hash="x")
    session.add(user)
    session.commit()
    session.refresh(user)

    collection = Collection(user_id=user.id, name="C", media_type=media_type)
    session.add(collection)
    session.commit()
    session.refresh(collection)

    items = []
    for title in titles:
        item = MediaItem(title=title, media_type=media_type, source=MediaSource.manual)
        session.add(item)
        session.commit()
        session.refresh(item)
        get_or_create_collection_item(session, collection.id, item.id)
        items.append(item)
    return collection, items


def test_select_matchup_raises_when_fewer_than_two_eligible(session):
    collection, _ = make_collection_with_items(session, ["Only One"])
    with pytest.raises(NoEligibleItemsError):
        select_matchup(session, collection.id, tag=None)


def test_select_matchup_excludes_not_experienced(session):
    collection, (a, b, c) = make_collection_with_items(session, ["A", "B", "C"])
    stats_b = get_or_create_collection_item(session, collection.id, b.id)
    stats_b.not_experienced = True
    session.add(stats_b)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, collection.id, tag=None)
        assert b.id not in (x, y)
        assert {x, y} <= {a.id, c.id}


def test_select_matchup_prefers_lowest_match_count(session):
    collection, (a, b, c) = make_collection_with_items(session, ["A", "B", "C"])
    stats_a = get_or_create_collection_item(session, collection.id, a.id)
    stats_a.match_count = 5
    stats_b = get_or_create_collection_item(session, collection.id, b.id)
    stats_b.match_count = 5
    session.add(stats_a)
    session.add(stats_b)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, collection.id, tag=None)
        assert c.id in (x, y)


def test_select_matchup_only_considers_items_in_the_collection(session):
    collection, (a, b) = make_collection_with_items(session, ["A", "B"])
    outside_item = MediaItem(title="Outside", media_type=MediaType.movie, source=MediaSource.manual)
    session.add(outside_item)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, collection.id, tag=None)
        assert outside_item.id not in (x, y)
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest backend/tests/test_pairing.py -v`
Expected: FAIL — `select_matchup() missing required positional argument: 'collection_id'`

- [ ] **Step 3: Implement**

Replace `backend/app/pairing.py`:

```python
import random

from sqlmodel import Session, select

from app.models import CollectionItem, MediaItem


class NoEligibleItemsError(Exception):
    pass


def select_matchup(session: Session, collection_id: int, tag: str | None) -> tuple[int, int]:
    rows = session.exec(
        select(CollectionItem, MediaItem)
        .where(CollectionItem.collection_id == collection_id)
        .where(CollectionItem.media_item_id == MediaItem.id)
    ).all()
    if tag is not None:
        rows = [(stats, item) for stats, item in rows if tag in item.tags]

    eligible = [(item, stats) for stats, item in rows if not stats.not_experienced]
    if len(eligible) < 2:
        raise NoEligibleItemsError(
            "Not enough eligible items for these filters. Broaden filters or import more items."
        )

    min_match_count = min(stats.match_count for _, stats in eligible)
    pivot_pool = [pair for pair in eligible if pair[1].match_count == min_match_count]
    pivot_item, pivot_stats = random.choice(pivot_pool)

    remaining = [pair for pair in eligible if pair[0].id != pivot_item.id]
    partner_item, _ = min(
        remaining, key=lambda pair: abs(pair[1].elo_rating - pivot_stats.elo_rating)
    )

    return pivot_item.id, partner_item.id
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest backend/tests/test_pairing.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/pairing.py backend/tests/test_pairing.py
git commit -m "feat: scope matchup pairing to a single collection"
```

---

### Task 8: Collection-scoped matchup endpoint + `ActiveSession`

**Files:**
- Modify: `backend/app/routers/matchup.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/tests/test_matchup.py`

**Interfaces:**
- Consumes: `select_matchup(session, collection_id, tag)` (Task 7), `get_or_create_collection_item` (Task 2), `get_owned_collection_or_404` (Task 3).
- Produces: `GET /api/matchup?collection_id=&tag=`, `POST /api/matchup/result?collection_id=`.

- [ ] **Step 1: Write the failing tests**

Replace `backend/tests/test_matchup.py`:

```python
def _add_items(client, collection_id, n=3, media_type="movie"):
    ids = []
    for i in range(n):
        resp = client.post(
            "/api/media",
            json={"title": f"Item {i}", "media_type": media_type, "tags": [], "collection_id": collection_id},
        )
        ids.append(resp.json()["id"])
    return ids


def test_matchup_resumes_same_pair_until_resolved(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    _add_items(auth_client, collection_id, 3)
    first = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()
    second = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()
    assert {i["id"] for i in first["items"]} == {i["id"] for i in second["items"]}


def test_submit_winner_updates_elo_and_advances(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    ids = _add_items(auth_client, collection_id, 3)
    pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    winner_id, loser_id = pair[0]["id"], pair[1]["id"]
    third_id = next(i for i in ids if i not in (winner_id, loser_id))

    resp = auth_client.post(
        "/api/matchup/result",
        params={"collection_id": collection_id},
        json={"result": "winner", "winner_id": winner_id, "loser_id": loser_id},
    )
    assert resp.status_code == 200

    next_pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    assert third_id in {i["id"] for i in next_pair}


def test_not_experienced_excludes_item_from_future_pairs(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    ids = _add_items(auth_client, collection_id, 3)
    pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    flagged_id = pair[0]["id"]

    resp = auth_client.post(
        "/api/matchup/result", params={"collection_id": collection_id}, json={"result": "not_experienced", "item_id": flagged_id}
    )
    assert resp.status_code == 200

    for _ in range(5):
        next_pair = auth_client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
        assert flagged_id not in {i["id"] for i in next_pair}
        auth_client.post(
            "/api/matchup/result",
            params={"collection_id": collection_id},
            json={"result": "winner", "winner_id": next_pair[0]["id"], "loser_id": next_pair[1]["id"]},
        )


def test_matchup_404_when_not_enough_items(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    resp = auth_client.get("/api/matchup", params={"collection_id": collection_id})
    assert resp.status_code == 404


def test_matchup_rejects_unowned_collection(auth_client, client, make_collection):
    collection_id = make_collection("Movies", "movie")
    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    resp = client.get("/api/matchup", params={"collection_id": collection_id})
    assert resp.status_code == 404


def test_two_collections_rank_the_same_item_independently(auth_client, make_collection):
    small = make_collection("Small List", "movie")
    big = make_collection("All Movies", "movie")
    _add_items(auth_client, small, 3)
    _add_items(auth_client, big, 3)

    pair = auth_client.get("/api/matchup", params={"collection_id": small}).json()["items"]
    auth_client.post(
        "/api/matchup/result",
        params={"collection_id": small},
        json={"result": "winner", "winner_id": pair[0]["id"], "loser_id": pair[1]["id"]},
    )

    small_board = auth_client.get("/api/leaderboard", params={"collection_id": small}).json()
    big_board = auth_client.get("/api/leaderboard", params={"collection_id": big}).json()
    small_ratings = {e["title"]: e["elo_rating"] for e in small_board["ranked"]}
    big_ratings = {e["title"]: e["elo_rating"] for e in big_board["ranked"]}
    assert any(small_ratings[t] != 1500.0 for t in small_ratings)
    assert all(r == 1500.0 for r in big_ratings.values())
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest backend/tests/test_matchup.py -v`
Expected: FAIL — `422` (missing required `collection_id` query param)

- [ ] **Step 3: Implement**

In `backend/app/schemas.py`, change `MatchupRead`:

```python
class MatchupRead(BaseModel):
    collection_id: int
    tag_filter: str | None
    items: list[MediaItemRead]
```

Replace `backend/app/routers/matchup.py`:

```python
from typing import Union

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.collection_items import get_or_create_collection_item
from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app.elo import apply_match_result
from app.models import ActiveSession, MediaItem, User
from app.pairing import NoEligibleItemsError, select_matchup
from app.schemas import MatchupRead, MatchupResultNotExperienced, MatchupResultWinner, MediaItemRead
from app.security import get_current_user

router = APIRouter(prefix="/api/matchup", tags=["matchup"])


def _get_or_create_session(session: Session, user_id: int, collection_id: int) -> ActiveSession:
    active = session.exec(
        select(ActiveSession).where(
            ActiveSession.user_id == user_id, ActiveSession.collection_id == collection_id
        )
    ).first()
    if active is None:
        active = ActiveSession(user_id=user_id, collection_id=collection_id)
        session.add(active)
        session.commit()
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

    if not active.current_pair_item_ids:
        try:
            item_a_id, item_b_id = select_matchup(session, collection_id, tag)
        except NoEligibleItemsError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        active.current_pair_item_ids = [item_a_id, item_b_id]

    session.add(active)
    session.commit()
    session.refresh(active)

    db_items = [session.get(MediaItem, item_id) for item_id in active.current_pair_item_ids]
    items = [MediaItemRead.model_validate(item, from_attributes=True) for item in db_items]
    return MatchupRead(collection_id=collection_id, tag_filter=tag, items=items)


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
        stats = get_or_create_collection_item(session, collection_id, data.item_id)
        stats.not_experienced = True
        session.add(stats)

    active.current_pair_item_ids = None
    session.add(active)
    session.commit()
    return {"detail": "Recorded"}
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest backend/tests/test_matchup.py -v`
Expected: PASS (note: this test file also exercises `/api/leaderboard?collection_id=`, which is implemented in Task 9 — run Task 9 before considering this task's last test green if running out of order)

- [ ] **Step 5: Commit**

```bash
git add backend/app/routers/matchup.py backend/app/schemas.py backend/tests/test_matchup.py
git commit -m "feat: scope matchup endpoint and active session to a collection"
```

---

### Task 9: Collection-scoped leaderboard and export

**Files:**
- Modify: `backend/app/leaderboard.py`
- Modify: `backend/app/routers/leaderboard.py`
- Modify: `backend/app/routers/export.py`
- Modify: `backend/tests/test_leaderboard.py`
- Modify: `backend/tests/test_export.py`

**Interfaces:**
- Consumes: `CollectionItem`, `MediaItem`, `get_owned_collection_or_404` (Task 3).
- Produces: `build_leaderboard(session, collection_id, tag) -> LeaderboardRead` — same return type as before, consumed by both routers below.

- [ ] **Step 1: Write the failing tests**

Replace `backend/tests/test_leaderboard.py`:

```python
def test_leaderboard_ranks_all_at_default_rating(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    for title in ["Low", "Mid", "High"]:
        auth_client.post("/api/media", json={"title": title, "media_type": "movie", "tags": [], "collection_id": collection_id})

    body = auth_client.get("/api/leaderboard", params={"collection_id": collection_id}).json()
    assert {e["title"] for e in body["ranked"]} == {"Low", "Mid", "High"}
    assert all(e["tier"] == "B" for e in body["ranked"])  # default 1500 falls in B band
    assert body["not_experienced"] == []


def test_leaderboard_separates_not_experienced(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    resp = auth_client.post("/api/media", json={"title": "Unseen", "media_type": "book", "tags": [], "collection_id": collection_id})
    item_id = resp.json()["id"]
    auth_client.patch(f"/api/media/{item_id}/stats", params={"collection_id": collection_id}, json={"not_experienced": True})

    body = auth_client.get("/api/leaderboard", params={"collection_id": collection_id}).json()
    assert body["ranked"] == []
    assert [e["title"] for e in body["not_experienced"]] == ["Unseen"]


def test_leaderboard_rejects_unowned_collection(auth_client, client, make_collection):
    collection_id = make_collection("Movies", "movie")
    client.post("/api/auth/register", json={"username": "other", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "other", "password": "secret123"})
    resp = client.get("/api/leaderboard", params={"collection_id": collection_id})
    assert resp.status_code == 404
```

Replace the two endpoint tests at the bottom of `backend/tests/test_export.py` (keep `test_to_markdown_formats_table` and `test_to_json_only_includes_ranked` as-is since they exercise `app.export` directly against a hand-built `LeaderboardRead` and are unaffected):

```python
def test_export_endpoint_markdown(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    auth_client.post("/api/media", json={"title": "Dune", "media_type": "movie", "tags": ["scifi"], "collection_id": collection_id})
    resp = auth_client.get("/api/export", params={"format": "markdown", "collection_id": collection_id})
    assert resp.status_code == 200
    assert "Dune" in resp.text


def test_export_endpoint_json(auth_client, make_collection):
    collection_id = make_collection("Movies", "movie")
    auth_client.post("/api/media", json={"title": "Dune", "media_type": "movie", "tags": ["scifi"], "collection_id": collection_id})
    resp = auth_client.get("/api/export", params={"format": "json", "collection_id": collection_id})
    assert resp.status_code == 200
    assert resp.json()[0]["title"] == "Dune"
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest backend/tests/test_leaderboard.py backend/tests/test_export.py -v`
Expected: FAIL — `422` (missing required `collection_id` query param)

- [ ] **Step 3: Implement**

Replace `backend/app/leaderboard.py`:

```python
from sqlmodel import Session, select

from app.models import CollectionItem, MediaItem
from app.schemas import LeaderboardEntry, LeaderboardRead
from app.tier import get_tier


def build_leaderboard(session: Session, collection_id: int, tag: str | None) -> LeaderboardRead:
    rows = session.exec(
        select(CollectionItem, MediaItem)
        .where(CollectionItem.collection_id == collection_id)
        .where(CollectionItem.media_item_id == MediaItem.id)
    ).all()
    if tag:
        rows = [(stats, item) for stats, item in rows if tag in item.tags]

    ranked: list[LeaderboardEntry] = []
    not_experienced: list[LeaderboardEntry] = []
    for stats, item in rows:
        entry = LeaderboardEntry(
            id=item.id,
            title=item.title,
            media_type=item.media_type,
            poster_url=item.poster_url,
            elo_rating=stats.elo_rating,
            match_count=stats.match_count,
            tier=get_tier(stats.elo_rating),
            tags=item.tags,
        )
        (not_experienced if stats.not_experienced else ranked).append(entry)

    ranked.sort(key=lambda e: e.elo_rating, reverse=True)
    return LeaderboardRead(ranked=ranked, not_experienced=not_experienced)
```

Replace `backend/app/routers/leaderboard.py`:

```python
from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app.leaderboard import build_leaderboard
from app.models import User
from app.schemas import LeaderboardRead
from app.security import get_current_user

router = APIRouter(prefix="/api/leaderboard", tags=["leaderboard"])


@router.get("", response_model=LeaderboardRead)
def get_leaderboard(
    collection_id: int,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, collection_id)
    return build_leaderboard(session, collection_id, tag)
```

Replace `backend/app/routers/export.py`:

```python
from fastapi import APIRouter, Depends, Response
from sqlmodel import Session

from app.collections_service import get_owned_collection_or_404
from app.db import get_session
from app.export import to_json, to_markdown
from app.leaderboard import build_leaderboard
from app.models import User
from app.security import get_current_user

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("")
def export_leaderboard(
    collection_id: int,
    format: str = "json",
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    get_owned_collection_or_404(session, user.id, collection_id)
    leaderboard = build_leaderboard(session, collection_id, tag)
    if format == "markdown":
        return Response(content=to_markdown(leaderboard), media_type="text/markdown")
    return Response(content=to_json(leaderboard), media_type="application/json")
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest backend/tests/test_leaderboard.py backend/tests/test_export.py backend/tests/test_matchup.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/leaderboard.py backend/app/routers/leaderboard.py backend/app/routers/export.py backend/tests/test_leaderboard.py backend/tests/test_export.py
git commit -m "feat: scope leaderboard and export to a collection"
```

---

### Task 10: Ingestion connectors and file/manual import target a collection

**Files:**
- Modify: `backend/app/ingestion/connectors.py`
- Modify: `backend/app/routers/ingest.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/tests/test_connectors.py`
- Modify: `backend/tests/test_ingest_file_endpoint.py`
- Modify: `backend/tests/test_ingestion_integration.py`
- Modify: `backend/tests/test_integration_flow.py`

**Interfaces:**
- Consumes: `get_or_create_collection_item` (Task 2).
- Produces: `run_plex_import(session, user, section_keys, collection_id)`, `run_steam_import(session, collection_id)`, `run_trakt_import(session, collection_id)` — all now create `CollectionItem` rows as a side effect.

- [ ] **Step 1: Write the failing tests**

In `backend/tests/test_connectors.py`, update every call site to pass a `collection_id` and assert membership. Replace the file:

```python
import pytest
import respx
from httpx import Response

from app.collections_service import create_collection
from app.ingestion.connectors import PlexNotConnectedError, run_plex_import, run_steam_import, run_trakt_import
from app.models import CollectionItem, MediaType, PlexConnection, User
from sqlmodel import select


def _make_user(session):
    user = User(username="plextester", password_hash="x")
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _make_collection(session, user, media_type=MediaType.movie):
    return create_collection(session, user.id, "Test", media_type)


def _mock_plex_section(section_key="1"):
    respx.get(f"https://plex.example:32400/library/sections/{section_key}/all").mock(
        return_value=Response(
            200,
            json={
                "MediaContainer": {
                    "Metadata": [
                        {
                            "title": "Inception",
                            "type": "movie",
                            "summary": "Dreams.",
                            "thumb": "/library/metadata/1/thumb",
                            "Genre": [{"tag": "Sci-Fi"}],
                        },
                        {
                            "title": "Breaking Bad",
                            "type": "show",
                            "summary": "Drugs.",
                            "thumb": "/library/metadata/2/thumb",
                            "Genre": [{"tag": "Crime"}],
                        },
                    ]
                }
            },
        )
    )


def test_run_plex_import_raises_when_not_connected(session):
    user = _make_user(session)
    collection = _make_collection(session, user)
    with pytest.raises(PlexNotConnectedError):
        run_plex_import(session, user, ["1"], collection.id)


@respx.mock
def test_run_plex_import_creates_items_from_server_and_adds_to_collection(session):
    user = _make_user(session)
    collection = _make_collection(session, user)
    session.add(PlexConnection(user_id=user.id, server_url="https://plex.example:32400", token="tok"))
    session.commit()
    _mock_plex_section()

    items = run_plex_import(session, user, ["1"], collection.id)
    titles = {i.title for i in items}
    assert "Inception" in titles
    assert "Breaking Bad" in titles
    assert all(i.source == "plex" for i in items)

    membership = session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection.id)).all()
    assert len(membership) == 2


@respx.mock
def test_run_plex_import_is_idempotent(session):
    user = _make_user(session)
    collection = _make_collection(session, user)
    session.add(PlexConnection(user_id=user.id, server_url="https://plex.example:32400", token="tok"))
    session.commit()
    _mock_plex_section()

    first = run_plex_import(session, user, ["1"], collection.id)
    second = run_plex_import(session, user, ["1"], collection.id)
    assert {i.id for i in first} == {i.id for i in second}

    membership = session.exec(select(CollectionItem).where(CollectionItem.collection_id == collection.id)).all()
    assert len(membership) == 2


def test_run_steam_import_creates_game_items(session):
    user = _make_user(session)
    collection = _make_collection(session, user, MediaType.game)
    items = run_steam_import(session, collection.id)
    assert all(i.media_type == "game" for i in items)
    assert any(i.external_ids and i.external_ids.get("steam_appid") == 620 for i in items)


def test_run_trakt_import_creates_movie_and_tv_items(session):
    user = _make_user(session)
    collection = _make_collection(session, user, MediaType.movie)
    items = run_trakt_import(session, collection.id)
    media_types = {i.media_type for i in items}
    assert media_types == {"movie", "tv"}
```

Replace `backend/tests/test_ingest_file_endpoint.py`:

```python
def test_ingest_json_file(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    payload = b'[{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]'
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.json", payload, "application/json")},
        data={"collection_id": str(collection_id)},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["imported"]) == 1
    assert body["errors"] == []


def test_ingest_txt_file_with_default_media_type(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    payload = b"Dune\nFoundation"
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.txt", payload, "text/plain")},
        data={"default_media_type": "book", "collection_id": str(collection_id)},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["imported"]) == 2


def test_ingest_file_partial_success_reports_errors(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    payload = b'[{"title": "Dune", "media_type": "book"}, {"title": "Missing Type"}]'
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.json", payload, "application/json")},
        data={"collection_id": str(collection_id)},
    )
    body = resp.json()
    assert len(body["imported"]) == 1
    assert len(body["errors"]) == 1
    assert body["errors"][0]["line"] == 2


def test_ingest_file_rejects_unsupported_extension(auth_client, make_collection):
    collection_id = make_collection("Books", "book")
    resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.csv", b"a,b,c", "text/csv")},
        data={"collection_id": str(collection_id)},
    )
    assert resp.status_code == 400
```

In `backend/tests/test_ingestion_integration.py`, update both tests to create collections and pass `collection_id` in every ingest call:

```python
@respx.mock
def test_connectors_and_file_import_populate_catalog(auth_client, make_collection):
    movies = make_collection("Movies", "movie")
    games = make_collection("Games", "game")
    books = make_collection("Books", "book")
    _connect_and_mock_plex(auth_client)
    plex_resp = auth_client.post("/api/ingest/plex", json={"section_keys": ["1"], "collection_id": movies})
    assert plex_resp.status_code == 200
    assert len(plex_resp.json()) == 2

    steam_resp = auth_client.post("/api/ingest/steam", json={"collection_id": games})
    assert steam_resp.status_code == 200

    trakt_resp = auth_client.post("/api/ingest/trakt", json={"collection_id": movies})
    assert trakt_resp.status_code == 200

    respx.get("https://openlibrary.org/search.json").mock(return_value=Response(200, json={"docs": []}))
    file_resp = auth_client.post(
        "/api/ingest/file",
        files={"file": ("list.json", b'[{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]', "application/json")},
        data={"collection_id": str(books)},
    )
    assert file_resp.status_code == 200
    assert len(file_resp.json()["imported"]) == 1

    catalog = auth_client.get("/api/media").json()
    titles = {i["title"] for i in catalog}
    assert {"Inception", "Breaking Bad", "Portal 2", "Cyberpunk 2077", "The Matrix", "The Wire", "Dune"} <= titles


@respx.mock
def test_connector_data_is_not_overwritten_by_enrichment(auth_client, monkeypatch, make_collection):
    from app.config import get_settings

    movies = make_collection("Movies", "movie")
    monkeypatch.setenv("TMDB_API_KEY", "fake-key")
    get_settings.cache_clear()
    respx.get("https://api.themoviedb.org/3/search/movie").mock(
        return_value=Response(200, json={"results": [{"poster_path": "/wrong.jpg", "overview": "Wrong overview."}]})
    )
    _connect_and_mock_plex(auth_client)

    resp = auth_client.post("/api/ingest/plex", json={"section_keys": ["1"], "collection_id": movies})
    items = resp.json()
    inception = next(i for i in items if i["title"] == "Inception")

    assert inception["poster_url"] == "https://plex.example:32400/library/metadata/1/thumb?X-Plex-Token=tok"
    assert "heist" in inception["summary"]
    get_settings.cache_clear()
```

In `backend/tests/test_integration_flow.py`, thread a collection through the flow:

```python
def test_full_flow_register_to_export(client):
    resp = client.post("/api/auth/register", json={"username": "flow", "password": "secret123"})
    assert resp.status_code == 201

    resp = client.post("/api/auth/login", json={"username": "flow", "password": "secret123"})
    assert resp.status_code == 200

    collection_id = client.post("/api/collections", json={"name": "Books", "media_type": "book"}).json()["id"]

    for title in ["A", "B", "C"]:
        resp = client.post(
            "/api/media", json={"title": title, "media_type": "book", "tags": ["fiction"], "collection_id": collection_id}
        )
        assert resp.status_code == 201

    pair = client.get("/api/matchup", params={"collection_id": collection_id}).json()["items"]
    assert len(pair) == 2

    resp = client.post(
        "/api/matchup/result",
        params={"collection_id": collection_id},
        json={"result": "winner", "winner_id": pair[0]["id"], "loser_id": pair[1]["id"]},
    )
    assert resp.status_code == 200

    board = client.get("/api/leaderboard", params={"collection_id": collection_id}).json()
    assert len(board["ranked"]) == 3

    export_resp = client.get("/api/export", params={"format": "json", "collection_id": collection_id})
    assert export_resp.status_code == 200
    assert len(export_resp.json()) == 3
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest backend/tests/test_connectors.py backend/tests/test_ingest_file_endpoint.py backend/tests/test_ingestion_integration.py backend/tests/test_integration_flow.py -v`
Expected: FAIL — `TypeError: run_plex_import() takes 3 positional arguments but 4 were given` / `422` on ingest endpoints

- [ ] **Step 3: Implement**

Add to `backend/app/schemas.py`:

```python
class IngestRequest(BaseModel):
    collection_id: int
```

Change `PlexImportRequest`:

```python
class PlexImportRequest(BaseModel):
    section_keys: list[str]
    collection_id: int
```

Replace `backend/app/ingestion/connectors.py`:

```python
import json
from pathlib import Path

import httpx
from sqlmodel import Session, select

from app.collection_items import get_or_create_collection_item
from app.ingestion import plex_client
from app.ingestion.enrichment import enrich_missing_metadata_batch
from app.ingestion.mappers import map_plex_item, map_steam_item, map_trakt_item
from app.ingestion.upsert import upsert_media_item
from app.models import MediaItem, PlexConnection, User

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class PlexNotConnectedError(Exception):
    pass


def _load_fixture(filename: str) -> list[dict]:
    with open(FIXTURES_DIR / filename, encoding="utf-8") as f:
        return json.load(f)


def _add_all_to_collection(session: Session, items: list[MediaItem], collection_id: int) -> None:
    for item in items:
        get_or_create_collection_item(session, collection_id, item.id)


def _run_connector(session: Session, mapper, fixture_filename: str, collection_id: int) -> list[MediaItem]:
    items = [upsert_media_item(session, mapper(raw)) for raw in _load_fixture(fixture_filename)]
    enrich_missing_metadata_batch(session, items)
    _add_all_to_collection(session, items, collection_id)
    return items


def run_plex_import(session: Session, user: User, section_keys: list[str], collection_id: int) -> list[MediaItem]:
    connection = session.exec(select(PlexConnection).where(PlexConnection.user_id == user.id)).first()
    if connection is None:
        raise PlexNotConnectedError("No Plex connection saved for this user")

    raw_items = []
    with httpx.Client() as client:
        for section_key in section_keys:
            raw_items.extend(
                plex_client.fetch_section_items(client, connection.server_url, connection.token, section_key)
            )

    items = [upsert_media_item(session, map_plex_item(raw)) for raw in raw_items]
    enrich_missing_metadata_batch(session, items)
    _add_all_to_collection(session, items, collection_id)
    return items


def run_steam_import(session: Session, collection_id: int) -> list[MediaItem]:
    return _run_connector(session, map_steam_item, "steam_sample.json", collection_id)


def run_trakt_import(session: Session, collection_id: int) -> list[MediaItem]:
    return _run_connector(session, map_trakt_item, "trakt_sample.json", collection_id)
```

Replace `backend/app/routers/ingest.py`:

```python
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from sqlmodel import Session

from app.collection_items import get_or_create_collection_item
from app.db import get_session
from app.ingestion.connectors import PlexNotConnectedError, run_plex_import, run_steam_import, run_trakt_import
from app.ingestion.enrichment import enrich_missing_metadata_batch
from app.ingestion.file_parser import parse_json_list, parse_txt_list, parse_yaml_list
from app.ingestion.upsert import upsert_media_item
from app.models import MediaSource, User
from app.schemas import IngestRequest, MediaItemRead, PlexImportRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.post("/plex", response_model=list[MediaItemRead])
def ingest_plex(
    body: PlexImportRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    try:
        return run_plex_import(session, user, body.section_keys, body.collection_id)
    except PlexNotConnectedError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/steam", response_model=list[MediaItemRead])
def ingest_steam(body: IngestRequest, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return run_steam_import(session, body.collection_id)


@router.post("/trakt", response_model=list[MediaItemRead])
def ingest_trakt(body: IngestRequest, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    return run_trakt_import(session, body.collection_id)


@router.post("/file")
async def ingest_file(
    file: UploadFile,
    collection_id: int = Form(...),
    default_media_type: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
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
            "title": row["title"], "media_type": row["media_type"], "tags": row["tags"],
            "source": MediaSource.file_import, "summary": None, "poster_url": None, "external_ids": None,
        })
        for row in rows
    ]
    enrich_missing_metadata_batch(session, items)
    for item in items:
        get_or_create_collection_item(session, collection_id, item.id)

    return {"imported": [item.id for item in items], "errors": errors}
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest backend/tests -v`
Expected: PASS (full suite green)

- [ ] **Step 5: Commit**

```bash
git add backend/app/ingestion/connectors.py backend/app/routers/ingest.py backend/app/schemas.py backend/tests/test_connectors.py backend/tests/test_ingest_file_endpoint.py backend/tests/test_ingestion_integration.py backend/tests/test_integration_flow.py
git commit -m "feat: require a target collection for every ingestion path"
```

---

### Task 11: Frontend — Collections store, API client, view, nav, route

**Files:**
- Create: `frontend/src/api/collections.js`
- Create: `frontend/src/stores/collections.js`
- Create: `frontend/src/views/CollectionsView.vue`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/components/NavRail.vue`

This is a UI feature with no existing frontend test harness in this repo (no test runner is configured for `frontend/`), so verification here is manual: run the dev server and exercise the flow in a browser per the **Testing** step below, rather than an automated test step.

**Interfaces:**
- Produces: `useCollectionsStore()` with `items`, `selectedId`, `selected` (getter), `load()`, `select(id)`, `create(name, mediaType)`, `rename(id, name)`, `remove(id)` — consumed by Task 12.

- [ ] **Step 1: Create the API client**

Create `frontend/src/api/collections.js`:

```js
import { del, get, patch, post } from './client'

export function list() {
  return get('/collections')
}

export function create(name, mediaType) {
  return post('/collections', { name, media_type: mediaType })
}

export function rename(id, name) {
  return patch(`/collections/${id}`, { name })
}

export function remove(id) {
  return del(`/collections/${id}`)
}
```

- [ ] **Step 2: Create the Pinia store**

Create `frontend/src/stores/collections.js`:

```js
import { defineStore } from 'pinia'

import * as collectionsApi from '../api/collections'

export const useCollectionsStore = defineStore('collections', {
  state: () => ({
    items: [],
    selectedId: null,
    loaded: false,
  }),
  getters: {
    selected(state) {
      return state.items.find((c) => c.id === state.selectedId) || null
    },
  },
  actions: {
    async load() {
      this.items = await collectionsApi.list()
      this.loaded = true
      if (this.selectedId === null && this.items.length > 0) {
        this.selectedId = this.items[0].id
      }
    },
    select(id) {
      this.selectedId = id
    },
    async create(name, mediaType) {
      const created = await collectionsApi.create(name, mediaType)
      this.items.push(created)
      this.selectedId = created.id
      return created
    },
    async rename(id, name) {
      const updated = await collectionsApi.rename(id, name)
      const index = this.items.findIndex((c) => c.id === id)
      if (index !== -1) this.items[index] = updated
    },
    async remove(id) {
      await collectionsApi.remove(id)
      this.items = this.items.filter((c) => c.id !== id)
      if (this.selectedId === id) {
        this.selectedId = this.items[0]?.id ?? null
      }
    },
  },
})
```

- [ ] **Step 3: Create the Collections view**

Create `frontend/src/views/CollectionsView.vue`:

```vue
<script setup>
import { onMounted, ref } from 'vue'

import { useCollectionsStore } from '../stores/collections'

const collections = useCollectionsStore()
const newName = ref('')
const newMediaType = ref('movie')
const renamingId = ref(null)
const renameValue = ref('')
const error = ref('')

onMounted(() => collections.load())

async function createCollection() {
  if (!newName.value.trim()) return
  error.value = ''
  try {
    await collections.create(newName.value.trim(), newMediaType.value)
    newName.value = ''
  } catch (err) {
    error.value = err.body?.detail || 'Failed to create collection.'
  }
}

function startRename(collection) {
  renamingId.value = collection.id
  renameValue.value = collection.name
}

async function confirmRename() {
  if (!renameValue.value.trim()) return
  await collections.rename(renamingId.value, renameValue.value.trim())
  renamingId.value = null
}

async function removeCollection(id) {
  await collections.remove(id)
}
</script>

<template>
  <div class="collections-view">
    <header>
      <h2>Collections</h2>
      <p class="subcopy">Each collection ranks its items independently.</p>
    </header>

    <section class="card">
      <h3>Create a collection</h3>
      <form @submit.prevent="createCollection">
        <input v-model="newName" type="text" placeholder="Name (e.g. All Plex Movies)" required />
        <select v-model="newMediaType">
          <option value="movie">Movie</option>
          <option value="tv">TV</option>
          <option value="game">Game</option>
          <option value="book">Book</option>
        </select>
        <button type="submit" class="primary">Create</button>
      </form>
      <p v-if="error" class="error">{{ error }}</p>
    </section>

    <section class="card">
      <h3>Your collections</h3>
      <ul class="collection-list">
        <li v-for="collection in collections.items" :key="collection.id" class="collection-row">
          <template v-if="renamingId === collection.id">
            <input v-model="renameValue" type="text" @keyup.enter="confirmRename" />
            <button type="button" @click="confirmRename">Save</button>
            <button type="button" @click="renamingId = null">Cancel</button>
          </template>
          <template v-else>
            <span class="collection-name">{{ collection.name }}</span>
            <span class="collection-meta">{{ collection.media_type }} · {{ collection.item_count }} items</span>
            <button type="button" @click="startRename(collection)">Rename</button>
            <button type="button" @click="removeCollection(collection.id)">Delete</button>
          </template>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.collections-view {
  padding: 24px;
  max-width: 720px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

header h2 {
  font-family: var(--font-display);
  margin: 0 0 4px;
}

.subcopy {
  color: var(--text-muted);
  font-size: 13px;
  margin: 0;
}

.card {
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card);
  padding: 18px;
}

.card h3 {
  font-family: var(--font-display);
  font-size: 14px;
  margin: 0 0 12px;
}

form {
  display: flex;
  gap: 10px;
}

input,
select {
  background: var(--bg-input);
  border: 1px solid var(--border-button);
  color: var(--text-primary);
  border-radius: var(--radius-chip);
  padding: 8px 10px;
  font-size: 13px;
}

.primary {
  background: var(--accent);
  color: var(--text-on-accent);
  border: none;
  border-radius: 9px;
  padding: 9px 14px;
  font-weight: 600;
  cursor: pointer;
}

.collection-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.collection-row {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
}

.collection-name {
  font-weight: 600;
}

.collection-meta {
  color: var(--text-muted);
  flex: 1;
}

.error {
  margin: 10px 0 0;
  color: var(--danger-text);
  font-size: 12.5px;
}
</style>
```

- [ ] **Step 4: Wire the route**

In `frontend/src/router/index.js`, add the route:

```js
{ path: '/collections', name: 'collections', component: () => import('../views/CollectionsView.vue') },
```

- [ ] **Step 5: Wire the nav item**

In `frontend/src/components/NavRail.vue`, add `'Collections'` to `NAV_ITEMS`:

```js
const NAV_ITEMS = [
  { name: 'matchup', label: 'Matchup' },
  { name: 'leaderboard', label: 'Leaderboard' },
  { name: 'import', label: 'Import' },
  { name: 'collections', label: 'Collections' },
]
```

- [ ] **Step 6: Manually verify**

Run the dev server (`npm run dev` in `frontend/`), log in, navigate to `/collections`, create a collection, rename it, delete it. Confirm the nav link and bottom-tab (mobile width) both show "Collections" and route correctly.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/api/collections.js frontend/src/stores/collections.js frontend/src/views/CollectionsView.vue frontend/src/router/index.js frontend/src/components/NavRail.vue
git commit -m "feat: add Collections management view"
```

---

### Task 12: Frontend — wire collection selection into Matchup, Leaderboard, Import

**Files:**
- Modify: `frontend/src/stores/matchup.js`
- Modify: `frontend/src/views/MatchupView.vue`
- Modify: `frontend/src/views/LeaderboardView.vue`
- Modify: `frontend/src/views/ImportView.vue`
- Modify: `frontend/src/api/plex.js`

**Interfaces:**
- Consumes: `useCollectionsStore()` (Task 11).

- [ ] **Step 1: Update the matchup store**

Replace `frontend/src/stores/matchup.js`:

```js
import { defineStore } from 'pinia'

import { get, post } from '../api/client'
import { useCollectionsStore } from './collections'

export const useMatchupStore = defineStore('matchup', {
  state: () => ({
    items: [],
    tagFilter: null,
    error: '',
  }),
  actions: {
    async loadMatchup() {
      const collections = useCollectionsStore()
      if (!collections.selectedId) {
        this.items = []
        return
      }
      this.error = ''
      const params = new URLSearchParams({ collection_id: collections.selectedId })
      if (this.tagFilter) params.set('tag', this.tagFilter)
      try {
        const result = await get(`/matchup?${params.toString()}`)
        this.items = result.items
      } catch (err) {
        this.items = []
        this.error = err.body?.detail || 'Could not load a matchup. Broaden your filters or import more items.'
      }
    },
    async submitWinner(winnerId, loserId) {
      const collections = useCollectionsStore()
      await post(`/matchup/result?collection_id=${collections.selectedId}`, {
        result: 'winner',
        winner_id: winnerId,
        loser_id: loserId,
      })
      await this.loadMatchup()
    },
    async submitNotExperienced(itemId) {
      const collections = useCollectionsStore()
      await post(`/matchup/result?collection_id=${collections.selectedId}`, {
        result: 'not_experienced',
        item_id: itemId,
      })
      await this.loadMatchup()
    },
    setTag(value) {
      this.tagFilter = value || null
    },
  },
})
```

- [ ] **Step 2: Update MatchupView to select a collection instead of a media type**

In `frontend/src/views/MatchupView.vue`, replace the `<script setup>` block's imports and filter bar logic:

```js
import { onBeforeUnmount, onMounted } from 'vue'

import MatchupCard from '../components/MatchupCard.vue'
import TagFilterChip from '../components/TagFilterChip.vue'
import { useCollectionsStore } from '../stores/collections'
import { useMatchupStore } from '../stores/matchup'

const matchup = useMatchupStore()
const collections = useCollectionsStore()

onMounted(async () => {
  if (!collections.loaded) await collections.load()
  matchup.loadMatchup()
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})

function setCollection(id) {
  collections.select(Number(id))
  matchup.loadMatchup()
}

function setTag(value) {
  matchup.setTag(value)
  matchup.loadMatchup()
}
```

(the `pick`, `notExperienced`, `skip`, `handleKeydown` functions stay as they were). Replace the `<header class="filter-bar">` block in the template:

```html
<header class="filter-bar">
  <select :value="collections.selectedId" @change="setCollection($event.target.value)">
    <option v-for="c in collections.items" :key="c.id" :value="c.id">{{ c.name }}</option>
  </select>
  <TagFilterChip
    :tag="matchup.tagFilter"
    @clear="setTag(null)"
    @update:tag="setTag"
  />
</header>
```

Remove the now-unused `SegmentedControl` import and `MEDIA_TYPE_OPTIONS` constant.

- [ ] **Step 3: Update LeaderboardView similarly**

In `frontend/src/views/LeaderboardView.vue`, replace the media-type `ref`/`SegmentedControl` with a collection selector. Replace the `<script setup>` block:

```js
import { computed, onMounted, ref } from 'vue'

import { get, patch } from '../api/client'
import LeaderboardListRow from '../components/LeaderboardListRow.vue'
import LeaderboardTierRow from '../components/LeaderboardTierRow.vue'
import TagFilterChip from '../components/TagFilterChip.vue'
import { useCollectionsStore } from '../stores/collections'

const TIER_ORDER = ['S', 'A', 'B', 'C']

const collections = useCollectionsStore()
const ranked = ref([])
const notExperienced = ref([])
const tag = ref(null)
const view = ref('tiers')
const notExperiencedExpanded = ref(false)

const tierGroups = computed(() =>
  TIER_ORDER.map((tierLetter) => ({
    tierLetter,
    entries: ranked.value.filter((entry) => entry.tier === tierLetter),
  })).filter((group) => group.entries.length > 0),
)

async function load() {
  if (!collections.selectedId) return
  const params = new URLSearchParams({ collection_id: collections.selectedId })
  if (tag.value) params.set('tag', tag.value)
  const board = await get(`/leaderboard?${params.toString()}`)
  ranked.value = board.ranked
  notExperienced.value = board.not_experienced
}

function selectCollection(id) {
  collections.select(Number(id))
  load()
}

async function markExperienced(itemId) {
  await patch(`/media/${itemId}/stats?collection_id=${collections.selectedId}`, { not_experienced: false })
  await load()
}

function exportUrl(format) {
  const params = new URLSearchParams({ format, collection_id: collections.selectedId })
  if (tag.value) params.set('tag', tag.value)
  return `/api/export?${params.toString()}`
}

onMounted(async () => {
  if (!collections.loaded) await collections.load()
  load()
})
```

Replace the `<header class="header-bar">` block in the template, swapping the `SegmentedControl` for a collection `<select>`:

```html
<header class="header-bar">
  <h2>Leaderboard</h2>
  <select :value="collections.selectedId" @change="selectCollection($event.target.value)">
    <option v-for="c in collections.items" :key="c.id" :value="c.id">{{ c.name }}</option>
  </select>
  <TagFilterChip :tag="tag" @clear="tag = null; load()" @update:tag="(value) => { tag = value; load() }" />
  <div class="view-toggle">
    <button type="button" value="tiers" :class="{ active: view === 'tiers' }" @click="view = 'tiers'">
      Tiers
    </button>
    <button type="button" value="list" :class="{ active: view === 'list' }" @click="view = 'list'">
      List
    </button>
  </div>
  <a :href="exportUrl('markdown')" download>Export Markdown</a>
  <a :href="exportUrl('json')" download>Export JSON</a>
</header>
```

- [ ] **Step 4: Update the Plex API client to accept a collection id**

Replace `frontend/src/api/plex.js`'s `importSections`:

```js
export function importSections(sectionKeys, collectionId) {
  return post('/ingest/plex', { section_keys: sectionKeys, collection_id: collectionId })
}
```

- [ ] **Step 5: Update ImportView to require a target collection for every import action**

In `frontend/src/views/ImportView.vue`, add collection state and a selector at the top of the script, and pass `collection_id` into every import call. Add to the imports and top-level state:

```js
import { onMounted, ref } from 'vue'

import { post } from '../api/client'
import * as plexApi from '../api/plex'
import { useCollectionsStore } from '../stores/collections'

const collections = useCollectionsStore()
```

Update `importPlexSections`, `runConnector`, `uploadFile`, and `addManually` to include `collections.selectedId`:

```js
async function importPlexSections() {
  if (!plexSelectedKeys.value.length || !collections.selectedId) return
  plexBusy.value = true
  plexStatus.value = 'Importing from Plex...'
  try {
    const items = await plexApi.importSections(plexSelectedKeys.value, collections.selectedId)
    plexStatus.value = `Imported ${items.length} items from Plex.`
  } catch (err) {
    plexStatus.value = err.body?.detail || 'Failed to import from Plex.'
  } finally {
    plexBusy.value = false
  }
}

async function runConnector(name) {
  if (!collections.selectedId) return
  connectorStatus.value = `Importing from ${name}...`
  try {
    const items = await post(`/ingest/${name}`, { collection_id: collections.selectedId })
    connectorStatus.value = `Imported ${items.length} items from ${name}.`
  } catch (err) {
    connectorStatus.value = err.body?.detail || `Failed to import from ${name}.`
  }
}

async function uploadFile(event) {
  const form = event.target
  const file = form.file.files[0]
  if (!file || !collections.selectedId) return
  const body = new FormData()
  body.append('file', file)
  body.append('collection_id', collections.selectedId)
  if (form.default_media_type.value) {
    body.append('default_media_type', form.default_media_type.value)
  }
  try {
    const result = await post('/ingest/file', body)
    fileStatus.value = `Imported ${result.imported.length} items, ${result.errors.length} errors.`
  } catch (err) {
    fileStatus.value = err.body?.detail || 'Failed to import file.'
  }
}
```

```js
async function addManually(event) {
  const form = event.target
  if (!collections.selectedId) return
  const tags = form.tags.value
    .split(',')
    .map((t) => t.trim())
    .filter(Boolean)
  try {
    await post('/media', {
      title: form.title.value,
      media_type: form.media_type.value,
      collection_id: collections.selectedId,
      tags,
      poster_url: form.poster_url.value || null,
      summary: form.summary.value || null,
    })
    manualStatus.value = `Added "${form.title.value}".`
    form.reset()
  } catch (err) {
    manualStatus.value = err.body?.detail || 'Failed to add item.'
  }
}
```

Update `onMounted` to load collections first:

```js
onMounted(async () => {
  if (!collections.loaded) await collections.load()
  await loadPlexConnection()
})
```

Add a collection selector at the top of the `<template>`, right after the `<header>` block:

```html
<section class="card">
  <h3>Target collection</h3>
  <select v-model="collections.selectedId">
    <option v-for="c in collections.items" :key="c.id" :value="c.id">{{ c.name }} ({{ c.media_type }})</option>
  </select>
  <p class="subcopy">All imports below add items to this collection. Create more in <router-link :to="{ name: 'collections' }">Collections</router-link>.</p>
</section>
```

- [ ] **Step 6: Manually verify the end-to-end flow**

Run the dev server, log in, create at least two collections of the same medium (e.g. "All Plex Movies" and "Top 10") via `/collections`, import a few items into each via `/import`, confirm `/` (Matchup) and `/leaderboard` show independent rankings per collection when switching the selector, and that voting in one collection does not change the Elo of the same title in the other.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/stores/matchup.js frontend/src/views/MatchupView.vue frontend/src/views/LeaderboardView.vue frontend/src/views/ImportView.vue frontend/src/api/plex.js
git commit -m "feat: wire collection selection into matchup, leaderboard, and import flows"
```
