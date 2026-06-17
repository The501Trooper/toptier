# MediaRanker Backend Core & Matchmaking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the FastAPI backend for MediaRanker: auth, the shared media catalog, the Elo/smart-pairing matchup engine (with session resume and "not experienced" handling), the leaderboard, and exports. No ingestion connectors, no frontend, no Docker yet — those are separate plans.

**Architecture:** FastAPI (async-capable, sync handlers using `Session` per request) + SQLModel over SQLite (Postgres-ready via `DATABASE_URL`). JWT stored in an httponly cookie. Stateless "current pair" matchup model persisted on `ActiveSession`. Pure-function modules (`elo.py`, `pairing.py`, `tier.py`, `export.py`) hold the logic that needs the heaviest unit testing; routers stay thin and call into them.

**Tech Stack:** Python 3.12, FastAPI, SQLModel, Alembic, PyJWT, bcrypt, pytest.

## Global Constraints

- Backend lives under `backend/app/`, tests under `backend/tests/`. Run all commands from `backend/`.
- No role system — any authenticated user can add/import media and manage their own stats.
- No ties in a matchup — a result is either `{"result": "winner", winner_id, loser_id}` or `{"result": "not_experienced", item_id}`.
- Elo K-factor by `match_count` (per item, before this match): `<5` → 40, `5-19` → 20, `>=20` → 10.
- Tier bands: `elo > 1800` → S, `elo >= 1600` → A, `elo >= 1400` → B, `elo >= 1200` → C, else D.
- Stateless current-pair model: `ActiveSession.current_pair_item_ids` holds the in-progress pair; no pre-generated queues.
- `UserMediaStats` defaults: `elo_rating=1500.0`, `match_count=0`, `not_experienced=False`.
- JWT cookie: name `access_token`, httponly, `SameSite=Lax`, 7-day expiry.

---

## File Structure

```
backend/
  requirements.txt
  app/
    __init__.py
    main.py            # FastAPI app, CORS, router includes, startup
    config.py          # pydantic-settings Settings
    db.py              # engine, get_session dependency
    models.py          # SQLModel: User, MediaItem, UserMediaStats, ActiveSession
    schemas.py          # Pydantic request/response models
    security.py         # password hashing, JWT, get_current_user
    elo.py               # expected_score, k_factor, apply_match_result
    tier.py               # get_tier
    stats.py               # get_or_create_stats
    pairing.py               # select_matchup, NoEligibleItemsError
    leaderboard.py             # build_leaderboard
    export.py                   # to_markdown, to_json
    routers/
      __init__.py
      auth.py
      media.py
      matchup.py
      leaderboard.py
      export.py
  tests/
    conftest.py
    test_health.py
    test_models.py
    test_security.py
    test_auth.py
    test_elo.py
    test_tier.py
    test_media.py
    test_stats.py
    test_pairing.py
    test_matchup.py
    test_leaderboard.py
    test_export.py
    test_integration_flow.py
```

---

### Task 1: Project scaffolding (FastAPI skeleton + config)

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/app/__init__.py` (empty)
- Create: `backend/app/config.py`
- Create: `backend/app/db.py`
- Create: `backend/app/main.py`
- Test: `backend/tests/test_health.py`

**Interfaces:**
- Produces: `app.config.get_settings() -> Settings` (fields: `database_url`, `jwt_secret`, `jwt_algorithm`, `jwt_expire_minutes`, `cors_origins`). `app.db.get_session()` dependency, `app.db.create_db_and_tables()`. `app.main.app` (FastAPI instance).

- [ ] **Step 1: Write `requirements.txt`**

```
fastapi>=0.110,<1.0
uvicorn[standard]>=0.29,<1.0
sqlmodel>=0.0.16,<1.0
alembic>=1.13,<2.0
pydantic-settings>=2.2,<3.0
bcrypt>=4.1,<5.0
pyjwt>=2.8,<3.0
httpx>=0.27,<1.0
pyyaml>=6.0,<7.0
pytest>=8.0,<9.0
pytest-asyncio>=0.23,<1.0
respx>=0.21,<1.0
```

- [ ] **Step 2: Install dependencies**

Run: `cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt` (Windows; use `.venv/bin/pip` on Linux/Mac)
Expected: all packages install with no errors.

- [ ] **Step 3: Write `app/config.py`**

```python
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./mediaranker.db"
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 10080
    cors_origins: list[str] = ["http://localhost:5173"]

    class Config:
        env_file = ".env"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 4: Write `app/db.py`**

```python
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

settings = get_settings()
connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)
engine = create_engine(settings.database_url, connect_args=connect_args)


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
```

- [ ] **Step 5: Write `app/main.py`**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import create_db_and_tables

settings = get_settings()
app = FastAPI(title="MediaRanker")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    create_db_and_tables()


@app.get("/health")
def health():
    return {"status": "ok"}
```

- [ ] **Step 6: Write the failing test**

```python
# backend/tests/test_health.py
from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok():
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
```

- [ ] **Step 7: Run test to verify it fails (module not wired yet)**

Run: `cd backend && pytest tests/test_health.py -v`
Expected: PASS (this is the first test against already-written code — confirm it actually passes; if `app.main` fails to import, fix the import error before proceeding).

- [ ] **Step 8: Commit**

```bash
git add backend/requirements.txt backend/app/__init__.py backend/app/config.py backend/app/db.py backend/app/main.py backend/tests/test_health.py
git commit -m "feat: scaffold FastAPI backend with health check"
```

---

### Task 2: Data models + test fixtures

**Files:**
- Create: `backend/app/models.py`
- Create: `backend/tests/conftest.py`
- Test: `backend/tests/test_models.py`

**Interfaces:**
- Consumes: `app.main.app` (Task 1), `app.db.get_session` (Task 1).
- Produces: `app.models.{MediaType, MediaSource, User, MediaItem, UserMediaStats, ActiveSession}`. Test fixtures `session` and `client` (in `conftest.py`), used by every later test file.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_models.py
import pytest
from sqlmodel.exc import IntegrityError  # re-exported from sqlalchemy

from app.models import MediaItem, MediaSource, MediaType, UserMediaStats, User


def test_create_media_item(session):
    item = MediaItem(title="The Matrix", media_type=MediaType.movie, source=MediaSource.manual, tags=["scifi"])
    session.add(item)
    session.commit()
    session.refresh(item)
    assert item.id is not None
    assert item.tags == ["scifi"]


def test_user_media_stats_unique_constraint(session):
    user = User(username="alice", password_hash="x")
    item = MediaItem(title="X", media_type=MediaType.book, source=MediaSource.manual)
    session.add(user)
    session.add(item)
    session.commit()
    session.refresh(user)
    session.refresh(item)

    session.add(UserMediaStats(user_id=user.id, media_item_id=item.id))
    session.commit()

    session.add(UserMediaStats(user_id=user.id, media_item_id=item.id))
    with pytest.raises(IntegrityError):
        session.commit()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_models.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.models'` (and conftest fixtures don't exist yet either).

- [ ] **Step 3: Write `app/models.py`**

```python
from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import Column, JSON, UniqueConstraint
from sqlmodel import Field, SQLModel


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
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MediaItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(index=True)
    media_type: MediaType = Field(index=True)
    poster_url: Optional[str] = None
    summary: Optional[str] = None
    source: MediaSource
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    external_ids: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)


class UserMediaStats(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("user_id", "media_item_id", name="uq_user_media"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    media_item_id: int = Field(foreign_key="mediaitem.id", index=True)
    elo_rating: float = Field(default=1500.0)
    match_count: int = Field(default=0)
    not_experienced: bool = Field(default=False)


class ActiveSession(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", unique=True, index=True)
    media_type_filter: Optional[MediaType] = None
    tag_filter: Optional[str] = None
    current_pair_item_ids: Optional[list[int]] = Field(default=None, sa_column=Column(JSON))
    updated_at: datetime = Field(default_factory=datetime.utcnow)
```

- [ ] **Step 4: Write `tests/conftest.py`**

```python
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.db import get_session
from app.main import app


@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session):
    def get_session_override():
        return session

    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture(name="auth_client")
def auth_client_fixture(client):
    client.post("/api/auth/register", json={"username": "tester", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "tester", "password": "secret123"})
    return client
```

Note: `auth_client` depends on the `/api/auth/*` routes that don't exist until
Task 4. It's defined here so it's available to every later test file without
editing `conftest.py` again — it will simply be unused until Task 4 lands.

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && pytest tests/test_models.py -v`
Expected: PASS (2 tests)

- [ ] **Step 6: Commit**

```bash
git add backend/app/models.py backend/tests/conftest.py backend/tests/test_models.py
git commit -m "feat: add SQLModel data models and shared test fixtures"
```

---

### Task 3: Security utilities (hashing, JWT, current-user dependency)

**Files:**
- Create: `backend/app/security.py`
- Test: `backend/tests/test_security.py`

**Interfaces:**
- Consumes: `app.config.get_settings` (Task 1), `app.db.get_session` (Task 1), `app.models.User` (Task 2).
- Produces: `hash_password(str) -> str`, `verify_password(str, str) -> bool`, `create_access_token(int) -> str`, `decode_access_token(str) -> int | None`, `get_current_user(request, session) -> User` (FastAPI dependency).

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_security.py
from app.security import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hash_roundtrip():
    hashed = hash_password("correct-horse")
    assert verify_password("correct-horse", hashed)
    assert not verify_password("wrong", hashed)


def test_token_roundtrip():
    token = create_access_token(42)
    assert decode_access_token(token) == 42


def test_invalid_token_returns_none():
    assert decode_access_token("not-a-real-token") is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_security.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.security'`

- [ ] **Step 3: Write `app/security.py`**

```python
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlmodel import Session

from app.config import get_settings
from app.db import get_session
from app.models import User

settings = get_settings()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_access_token(user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return int(payload["sub"])
    except jwt.PyJWTError:
        return None


def get_current_user(request: Request, session: Session = Depends(get_session)) -> User:
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    user_id = decode_access_token(token)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_security.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/security.py backend/tests/test_security.py
git commit -m "feat: add password hashing, JWT, and current-user dependency"
```

---

### Task 4: Auth router (register, login, logout, me)

**Files:**
- Create: `backend/app/schemas.py`
- Create: `backend/app/routers/__init__.py` (empty)
- Create: `backend/app/routers/auth.py`
- Modify: `backend/app/main.py` (include router)
- Test: `backend/tests/test_auth.py`

**Interfaces:**
- Consumes: `app.security.{hash_password, verify_password, create_access_token, get_current_user}` (Task 3), `app.models.User` (Task 2).
- Produces: `app.schemas.{UserCreate, UserRead}`. Routes `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_auth.py
def test_register_then_login_sets_cookie(client):
    resp = client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
    assert resp.status_code == 201
    assert resp.json()["username"] == "alice"

    resp = client.post("/api/auth/login", json={"username": "alice", "password": "secret123"})
    assert resp.status_code == 200
    assert "access_token" in resp.cookies


def test_duplicate_register_fails(client):
    client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    resp = client.post("/api/auth/register", json={"username": "bob", "password": "other"})
    assert resp.status_code == 400


def test_me_requires_auth(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401

    client.post("/api/auth/register", json={"username": "carol", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "carol", "password": "secret123"})
    resp = client.get("/api/auth/me")
    assert resp.status_code == 200
    assert resp.json()["username"] == "carol"


def test_logout_clears_cookie(client):
    client.post("/api/auth/register", json={"username": "dave", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "dave", "password": "secret123"})
    resp = client.post("/api/auth/logout")
    assert resp.status_code == 200
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_auth.py -v`
Expected: FAIL with 404s (routes don't exist) / `ModuleNotFoundError: No module named 'app.schemas'`

- [ ] **Step 3: Write `app/schemas.py`**

```python
from datetime import datetime

from pydantic import BaseModel


class UserCreate(BaseModel):
    username: str
    password: str


class UserRead(BaseModel):
    id: int
    username: str
    created_at: datetime
```

- [ ] **Step 4: Write `app/routers/auth.py`**

```python
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlmodel import Session, select

from app.db import get_session
from app.models import User
from app.schemas import UserCreate, UserRead
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

COOKIE_NAME = "access_token"


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, session: Session = Depends(get_session)):
    existing = session.exec(select(User).where(User.username == data.username)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already taken")
    user = User(username=data.username, password_hash=hash_password(data.password))
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.post("/login", response_model=UserRead)
def login(data: UserCreate, response: Response, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.username == data.username)).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_access_token(user.id)
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax", max_age=7 * 24 * 3600)
    return user


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"detail": "Logged out"}


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
    return user
```

- [ ] **Step 5: Wire the router into `app/main.py`**

Add near the top:
```python
from app.routers import auth
```
Add after the `app = FastAPI(...)` / middleware block:
```python
app.include_router(auth.router)
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && pytest tests/test_auth.py -v`
Expected: PASS (4 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas.py backend/app/routers/__init__.py backend/app/routers/auth.py backend/app/main.py backend/tests/test_auth.py
git commit -m "feat: add auth endpoints (register, login, logout, me)"
```

---

### Task 5: Elo math utilities

**Files:**
- Create: `backend/app/elo.py`
- Test: `backend/tests/test_elo.py`

**Interfaces:**
- Produces: `expected_score(float, float) -> float`, `k_factor(int) -> int`, `apply_match_result(winner_rating, winner_match_count, loser_rating, loser_match_count) -> tuple[float, float]`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_elo.py
import math

from app.elo import apply_match_result, expected_score, k_factor


def test_expected_score_equal_ratings_is_half():
    assert math.isclose(expected_score(1500, 1500), 0.5)


def test_expected_score_favors_higher_rating():
    assert expected_score(1600, 1400) > 0.5
    assert expected_score(1400, 1600) < 0.5


def test_k_factor_tiers():
    assert k_factor(0) == 40
    assert k_factor(4) == 40
    assert k_factor(5) == 20
    assert k_factor(19) == 20
    assert k_factor(20) == 10
    assert k_factor(100) == 10


def test_apply_match_result_equal_ratings_provisional():
    new_winner, new_loser = apply_match_result(1500, 0, 1500, 0)
    assert math.isclose(new_winner, 1520.0)
    assert math.isclose(new_loser, 1480.0)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_elo.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.elo'`

- [ ] **Step 3: Write `app/elo.py`**

```python
def expected_score(rating_a: float, rating_b: float) -> float:
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))


def k_factor(match_count: int) -> int:
    if match_count < 5:
        return 40
    if match_count < 20:
        return 20
    return 10


def apply_match_result(
    winner_rating: float,
    winner_match_count: int,
    loser_rating: float,
    loser_match_count: int,
) -> tuple[float, float]:
    expected_winner = expected_score(winner_rating, loser_rating)
    expected_loser = expected_score(loser_rating, winner_rating)
    new_winner = winner_rating + k_factor(winner_match_count) * (1 - expected_winner)
    new_loser = loser_rating + k_factor(loser_match_count) * (0 - expected_loser)
    return new_winner, new_loser
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_elo.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/elo.py backend/tests/test_elo.py
git commit -m "feat: add Elo rating math utilities"
```

---

### Task 6: Tier band utility

**Files:**
- Create: `backend/app/tier.py`
- Test: `backend/tests/test_tier.py`

**Interfaces:**
- Produces: `get_tier(float) -> str` (one of `"S"`, `"A"`, `"B"`, `"C"`, `"D"`).

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_tier.py
from app.tier import get_tier


def test_tier_boundaries():
    assert get_tier(1801) == "S"
    assert get_tier(1800) == "A"
    assert get_tier(1600) == "A"
    assert get_tier(1599) == "B"
    assert get_tier(1400) == "B"
    assert get_tier(1399) == "C"
    assert get_tier(1200) == "C"
    assert get_tier(1199) == "D"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_tier.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.tier'`

- [ ] **Step 3: Write `app/tier.py`**

```python
def get_tier(elo_rating: float) -> str:
    if elo_rating > 1800:
        return "S"
    if elo_rating >= 1600:
        return "A"
    if elo_rating >= 1400:
        return "B"
    if elo_rating >= 1200:
        return "C"
    return "D"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_tier.py -v`
Expected: PASS (1 test)

- [ ] **Step 5: Commit**

```bash
git add backend/app/tier.py backend/tests/test_tier.py
git commit -m "feat: add Elo-to-tier band mapping"
```

---

### Task 7: Media catalog endpoints

**Files:**
- Modify: `backend/app/schemas.py` (add `MediaItemCreate`, `MediaItemRead`)
- Create: `backend/app/routers/media.py`
- Modify: `backend/app/main.py` (include router)
- Test: `backend/tests/test_media.py`

**Interfaces:**
- Consumes: `app.security.get_current_user` (Task 3), `app.models.{MediaItem, MediaSource, MediaType}` (Task 2).
- Produces: `app.schemas.{MediaItemCreate, MediaItemRead}`. Routes `POST /api/media`, `GET /api/media`, `GET /api/media/{id}`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_media.py
def test_create_and_get_media_item(auth_client):
    resp = auth_client.post(
        "/api/media", json={"title": "The Matrix", "media_type": "movie", "tags": ["scifi", "action"]}
    )
    assert resp.status_code == 201
    item_id = resp.json()["id"]
    assert resp.json()["source"] == "manual"

    resp = auth_client.get(f"/api/media/{item_id}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "The Matrix"


def test_list_filters_by_media_type_and_tag(auth_client):
    auth_client.post("/api/media", json={"title": "Movie A", "media_type": "movie", "tags": ["scifi"]})
    auth_client.post("/api/media", json={"title": "Game A", "media_type": "game", "tags": ["rpg"]})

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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_media.py -v`
Expected: FAIL with 404s (routes don't exist yet)

- [ ] **Step 3: Add to `app/schemas.py`**

```python
from app.models import MediaSource, MediaType


class MediaItemCreate(BaseModel):
    title: str
    media_type: MediaType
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
```

- [ ] **Step 4: Write `app/routers/media.py`**

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.models import MediaItem, MediaSource, MediaType, User
from app.schemas import MediaItemCreate, MediaItemRead
from app.security import get_current_user

router = APIRouter(prefix="/api/media", tags=["media"])


@router.post("", response_model=MediaItemRead, status_code=201)
def create_media_item(
    data: MediaItemCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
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
    return item


@router.get("", response_model=list[MediaItemRead])
def list_media_items(
    media_type: MediaType | None = None,
    tag: str | None = None,
    search: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    query = select(MediaItem)
    if media_type:
        query = query.where(MediaItem.media_type == media_type)
    items = session.exec(query).all()
    if tag:
        items = [i for i in items if tag in i.tags]
    if search:
        needle = search.lower()
        items = [i for i in items if needle in i.title.lower()]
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
```

Tag/search filtering is done in Python after the SQL query rather than with
JSON-containment SQL, since that syntax differs between SQLite and Postgres —
simpler and portable at the catalog sizes this app expects.

- [ ] **Step 5: Wire the router into `app/main.py`**

Add to the imports: `from app.routers import auth, media`
Add: `app.include_router(media.router)`

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && pytest tests/test_media.py -v`
Expected: PASS (4 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas.py backend/app/routers/media.py backend/app/main.py backend/tests/test_media.py
git commit -m "feat: add media catalog endpoints"
```

---

### Task 8: Per-user stats helper + not-experienced PATCH endpoint

**Files:**
- Create: `backend/app/stats.py`
- Modify: `backend/app/schemas.py` (add `MediaStatsUpdate`, `MediaStatsRead`)
- Modify: `backend/app/routers/media.py` (add PATCH route)
- Test: `backend/tests/test_stats.py`

**Interfaces:**
- Consumes: `app.models.UserMediaStats` (Task 2).
- Produces: `get_or_create_stats(session, user_id, media_item_id) -> UserMediaStats` — used by Tasks 9, 10, 11. Route `PATCH /api/media/{id}/stats`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_stats.py
from app.models import MediaItem, MediaSource, MediaType
from app.stats import get_or_create_stats


def test_get_or_create_stats_creates_default(session):
    item = MediaItem(title="X", media_type=MediaType.movie, source=MediaSource.manual)
    session.add(item)
    session.commit()
    session.refresh(item)

    stats = get_or_create_stats(session, user_id=1, media_item_id=item.id)
    assert stats.elo_rating == 1500.0
    assert stats.match_count == 0
    assert stats.not_experienced is False

    again = get_or_create_stats(session, user_id=1, media_item_id=item.id)
    assert again.id == stats.id


def test_patch_stats_marks_not_experienced(auth_client):
    resp = auth_client.post("/api/media", json={"title": "Y", "media_type": "book", "tags": []})
    item_id = resp.json()["id"]

    resp = auth_client.patch(f"/api/media/{item_id}/stats", json={"not_experienced": True})
    assert resp.status_code == 200
    assert resp.json()["not_experienced"] is True

    resp = auth_client.patch(f"/api/media/{item_id}/stats", json={"not_experienced": False})
    assert resp.json()["not_experienced"] is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_stats.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.stats'`

- [ ] **Step 3: Write `app/stats.py`**

```python
from sqlmodel import Session, select

from app.models import UserMediaStats


def get_or_create_stats(session: Session, user_id: int, media_item_id: int) -> UserMediaStats:
    stats = session.exec(
        select(UserMediaStats).where(
            UserMediaStats.user_id == user_id,
            UserMediaStats.media_item_id == media_item_id,
        )
    ).first()
    if stats is None:
        stats = UserMediaStats(user_id=user_id, media_item_id=media_item_id)
        session.add(stats)
        session.commit()
        session.refresh(stats)
    return stats
```

- [ ] **Step 4: Add to `app/schemas.py`**

```python
class MediaStatsUpdate(BaseModel):
    not_experienced: bool | None = None


class MediaStatsRead(BaseModel):
    media_item_id: int
    elo_rating: float
    match_count: int
    not_experienced: bool
```

- [ ] **Step 5: Add the PATCH route to `app/routers/media.py`**

Add to the imports: `from app.schemas import MediaStatsRead, MediaStatsUpdate` and `from app.stats import get_or_create_stats`

```python
@router.patch("/{item_id}/stats", response_model=MediaStatsRead)
def update_media_stats(
    item_id: int,
    data: MediaStatsUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    item = session.get(MediaItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Media item not found")
    stats = get_or_create_stats(session, user.id, item_id)
    if data.not_experienced is not None:
        stats.not_experienced = data.not_experienced
    session.add(stats)
    session.commit()
    session.refresh(stats)
    return stats
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && pytest tests/test_stats.py -v`
Expected: PASS (2 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/stats.py backend/app/schemas.py backend/app/routers/media.py backend/tests/test_stats.py
git commit -m "feat: add per-user stats helper and not-experienced toggle"
```

---

### Task 9: Smart pairing algorithm

**Files:**
- Create: `backend/app/pairing.py`
- Test: `backend/tests/test_pairing.py`

**Interfaces:**
- Consumes: `app.stats.get_or_create_stats` (Task 8), `app.models.{MediaItem, MediaType}` (Task 2).
- Produces: `select_matchup(session, user_id, media_type, tag) -> tuple[int, int]`, `NoEligibleItemsError` — used by Task 10.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_pairing.py
import pytest

from app.models import MediaItem, MediaSource, MediaType
from app.pairing import NoEligibleItemsError, select_matchup
from app.stats import get_or_create_stats


def make_item(session, title, media_type=MediaType.movie):
    item = MediaItem(title=title, media_type=media_type, source=MediaSource.manual)
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def test_select_matchup_raises_when_fewer_than_two_eligible(session):
    make_item(session, "Only One")
    with pytest.raises(NoEligibleItemsError):
        select_matchup(session, user_id=1, media_type=None, tag=None)


def test_select_matchup_excludes_not_experienced(session):
    a = make_item(session, "A")
    b = make_item(session, "B")
    c = make_item(session, "C")
    stats_b = get_or_create_stats(session, 1, b.id)
    stats_b.not_experienced = True
    session.add(stats_b)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, user_id=1, media_type=None, tag=None)
        assert b.id not in (x, y)
        assert {x, y} <= {a.id, c.id}


def test_select_matchup_prefers_lowest_match_count(session):
    a = make_item(session, "A")
    b = make_item(session, "B")
    c = make_item(session, "C")
    stats_a = get_or_create_stats(session, 1, a.id)
    stats_a.match_count = 5
    stats_b = get_or_create_stats(session, 1, b.id)
    stats_b.match_count = 5
    session.add(stats_a)
    session.add(stats_b)
    session.commit()

    for _ in range(10):
        x, y = select_matchup(session, user_id=1, media_type=None, tag=None)
        assert c.id in (x, y)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_pairing.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.pairing'`

- [ ] **Step 3: Write `app/pairing.py`**

```python
import random

from sqlmodel import Session, select

from app.models import MediaItem, MediaType
from app.stats import get_or_create_stats


class NoEligibleItemsError(Exception):
    pass


def select_matchup(
    session: Session,
    user_id: int,
    media_type: MediaType | None,
    tag: str | None,
) -> tuple[int, int]:
    query = select(MediaItem)
    if media_type:
        query = query.where(MediaItem.media_type == media_type)
    candidates = session.exec(query).all()
    if tag:
        candidates = [c for c in candidates if tag in c.tags]

    eligible = []
    for item in candidates:
        stats = get_or_create_stats(session, user_id, item.id)
        if not stats.not_experienced:
            eligible.append((item, stats))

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

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_pairing.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/pairing.py backend/tests/test_pairing.py
git commit -m "feat: add smart pairing algorithm"
```

---

### Task 10: Matchup endpoints (resume, winner, not-experienced)

**Files:**
- Modify: `backend/app/schemas.py` (add `MatchupRead`, `MatchupResultWinner`, `MatchupResultNotExperienced`)
- Create: `backend/app/routers/matchup.py`
- Modify: `backend/app/main.py` (include router)
- Test: `backend/tests/test_matchup.py`

**Interfaces:**
- Consumes: `app.pairing.{select_matchup, NoEligibleItemsError}` (Task 9), `app.stats.get_or_create_stats` (Task 8), `app.elo.apply_match_result` (Task 5), `app.models.ActiveSession` (Task 2).
- Produces: Routes `GET /api/matchup`, `POST /api/matchup/result`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_matchup.py
def _add_items(client, n=3, media_type="movie"):
    ids = []
    for i in range(n):
        resp = client.post("/api/media", json={"title": f"Item {i}", "media_type": media_type, "tags": []})
        ids.append(resp.json()["id"])
    return ids


def test_matchup_resumes_same_pair_until_resolved(auth_client):
    _add_items(auth_client, 3)
    first = auth_client.get("/api/matchup").json()
    second = auth_client.get("/api/matchup").json()
    assert {i["id"] for i in first["items"]} == {i["id"] for i in second["items"]}


def test_submit_winner_updates_elo_and_advances(auth_client):
    ids = _add_items(auth_client, 3)
    pair = auth_client.get("/api/matchup").json()["items"]
    winner_id, loser_id = pair[0]["id"], pair[1]["id"]
    third_id = next(i for i in ids if i not in (winner_id, loser_id))

    resp = auth_client.post(
        "/api/matchup/result", json={"result": "winner", "winner_id": winner_id, "loser_id": loser_id}
    )
    assert resp.status_code == 200

    next_pair = auth_client.get("/api/matchup").json()["items"]
    assert third_id in {i["id"] for i in next_pair}


def test_not_experienced_excludes_item_from_future_pairs(auth_client):
    ids = _add_items(auth_client, 3)
    pair = auth_client.get("/api/matchup").json()["items"]
    flagged_id = pair[0]["id"]

    resp = auth_client.post(
        "/api/matchup/result", json={"result": "not_experienced", "item_id": flagged_id}
    )
    assert resp.status_code == 200

    for _ in range(5):
        next_pair = auth_client.get("/api/matchup").json()["items"]
        assert flagged_id not in {i["id"] for i in next_pair}
        auth_client.post(
            "/api/matchup/result",
            json={"result": "winner", "winner_id": next_pair[0]["id"], "loser_id": next_pair[1]["id"]},
        )


def test_matchup_404_when_not_enough_items(auth_client):
    resp = auth_client.get("/api/matchup")
    assert resp.status_code == 404
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_matchup.py -v`
Expected: FAIL with 404s (routes don't exist yet)

- [ ] **Step 3: Add to `app/schemas.py`**

Add `from typing import Literal` to the existing `from pydantic import BaseModel`
import line at the top of `schemas.py` (becomes two separate import lines).
`MediaItemRead` needs no new import — it's already defined earlier in this
same file.

```python
class MatchupRead(BaseModel):
    media_type_filter: MediaType | None
    tag_filter: str | None
    items: list[MediaItemRead]


class MatchupResultWinner(BaseModel):
    result: Literal["winner"]
    winner_id: int
    loser_id: int


class MatchupResultNotExperienced(BaseModel):
    result: Literal["not_experienced"]
    item_id: int
```

- [ ] **Step 4: Write `app/routers/matchup.py`**

```python
from typing import Union

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.elo import apply_match_result
from app.models import ActiveSession, MediaItem, MediaType, User
from app.pairing import NoEligibleItemsError, select_matchup
from app.schemas import MatchupRead, MatchupResultNotExperienced, MatchupResultWinner
from app.security import get_current_user
from app.stats import get_or_create_stats

router = APIRouter(prefix="/api/matchup", tags=["matchup"])


def _get_or_create_session(session: Session, user_id: int) -> ActiveSession:
    active = session.exec(select(ActiveSession).where(ActiveSession.user_id == user_id)).first()
    if active is None:
        active = ActiveSession(user_id=user_id)
        session.add(active)
        session.commit()
        session.refresh(active)
    return active


@router.get("", response_model=MatchupRead)
def get_matchup(
    media_type: MediaType | None = None,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    active = _get_or_create_session(session, user.id)

    filters_changed = active.media_type_filter != media_type or active.tag_filter != tag
    if filters_changed:
        active.media_type_filter = media_type
        active.tag_filter = tag
        active.current_pair_item_ids = None

    if not active.current_pair_item_ids:
        try:
            item_a_id, item_b_id = select_matchup(session, user.id, media_type, tag)
        except NoEligibleItemsError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        active.current_pair_item_ids = [item_a_id, item_b_id]

    session.add(active)
    session.commit()
    session.refresh(active)

    items = [session.get(MediaItem, item_id) for item_id in active.current_pair_item_ids]
    return MatchupRead(media_type_filter=media_type, tag_filter=tag, items=items)


@router.post("/result")
def submit_matchup_result(
    data: Union[MatchupResultWinner, MatchupResultNotExperienced],
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    active = _get_or_create_session(session, user.id)
    current_pair = set(active.current_pair_item_ids or [])

    if data.result == "winner":
        if {data.winner_id, data.loser_id} != current_pair:
            raise HTTPException(status_code=400, detail="Pair does not match the active matchup")
        winner_stats = get_or_create_stats(session, user.id, data.winner_id)
        loser_stats = get_or_create_stats(session, user.id, data.loser_id)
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
        stats = get_or_create_stats(session, user.id, data.item_id)
        stats.not_experienced = True
        session.add(stats)

    active.current_pair_item_ids = None
    session.add(active)
    session.commit()
    return {"detail": "Recorded"}
```

- [ ] **Step 5: Wire the router into `app/main.py`**

Add to the imports: `from app.routers import auth, matchup, media`
Add: `app.include_router(matchup.router)`

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && pytest tests/test_matchup.py -v`
Expected: PASS (4 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas.py backend/app/routers/matchup.py backend/app/main.py backend/tests/test_matchup.py
git commit -m "feat: add matchup endpoints with resume and not-experienced handling"
```

---

### Task 11: Leaderboard

**Files:**
- Modify: `backend/app/schemas.py` (add `LeaderboardEntry`, `LeaderboardRead`)
- Create: `backend/app/leaderboard.py`
- Create: `backend/app/routers/leaderboard.py`
- Modify: `backend/app/main.py` (include router)
- Test: `backend/tests/test_leaderboard.py`

**Interfaces:**
- Consumes: `app.stats.get_or_create_stats` (Task 8), `app.tier.get_tier` (Task 6), `app.models.{MediaItem, MediaType}` (Task 2).
- Produces: `build_leaderboard(session, user_id, media_type, tag) -> LeaderboardRead` — used by Task 12. Route `GET /api/leaderboard`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_leaderboard.py
def test_leaderboard_ranks_all_at_default_rating(auth_client):
    for title in ["Low", "Mid", "High"]:
        auth_client.post("/api/media", json={"title": title, "media_type": "movie", "tags": []})

    body = auth_client.get("/api/leaderboard").json()
    assert {e["title"] for e in body["ranked"]} == {"Low", "Mid", "High"}
    assert all(e["tier"] == "B" for e in body["ranked"])  # default 1500 falls in B band
    assert body["not_experienced"] == []


def test_leaderboard_separates_not_experienced(auth_client):
    resp = auth_client.post("/api/media", json={"title": "Unseen", "media_type": "book", "tags": []})
    item_id = resp.json()["id"]
    auth_client.patch(f"/api/media/{item_id}/stats", json={"not_experienced": True})

    body = auth_client.get("/api/leaderboard").json()
    assert body["ranked"] == []
    assert [e["title"] for e in body["not_experienced"]] == ["Unseen"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_leaderboard.py -v`
Expected: FAIL with 404 (route doesn't exist yet)

- [ ] **Step 3: Add to `app/schemas.py`**

```python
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
```

- [ ] **Step 4: Write `app/leaderboard.py`**

```python
from sqlmodel import Session, select

from app.models import MediaItem, MediaType
from app.schemas import LeaderboardEntry, LeaderboardRead
from app.stats import get_or_create_stats
from app.tier import get_tier


def build_leaderboard(
    session: Session, user_id: int, media_type: MediaType | None, tag: str | None
) -> LeaderboardRead:
    query = select(MediaItem)
    if media_type:
        query = query.where(MediaItem.media_type == media_type)
    items = session.exec(query).all()
    if tag:
        items = [i for i in items if tag in i.tags]

    ranked: list[LeaderboardEntry] = []
    not_experienced: list[LeaderboardEntry] = []
    for item in items:
        stats = get_or_create_stats(session, user_id, item.id)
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

- [ ] **Step 5: Write `app/routers/leaderboard.py`**

```python
from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.leaderboard import build_leaderboard
from app.models import MediaType, User
from app.schemas import LeaderboardRead
from app.security import get_current_user

router = APIRouter(prefix="/api/leaderboard", tags=["leaderboard"])


@router.get("", response_model=LeaderboardRead)
def get_leaderboard(
    media_type: MediaType | None = None,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return build_leaderboard(session, user.id, media_type, tag)
```

- [ ] **Step 6: Wire the router into `app/main.py`**

Add to the imports: `from app.routers import auth, leaderboard, matchup, media`
Add: `app.include_router(leaderboard.router)`

- [ ] **Step 7: Run test to verify it passes**

Run: `cd backend && pytest tests/test_leaderboard.py -v`
Expected: PASS (2 tests)

- [ ] **Step 8: Commit**

```bash
git add backend/app/schemas.py backend/app/leaderboard.py backend/app/routers/leaderboard.py backend/app/main.py backend/tests/test_leaderboard.py
git commit -m "feat: add leaderboard endpoint with tier bands"
```

---

### Task 12: Export (Markdown / JSON)

**Files:**
- Create: `backend/app/export.py`
- Create: `backend/app/routers/export.py`
- Modify: `backend/app/main.py` (include router)
- Test: `backend/tests/test_export.py`

**Interfaces:**
- Consumes: `app.leaderboard.build_leaderboard` (Task 11), `app.schemas.LeaderboardRead` (Task 11).
- Produces: `to_markdown(LeaderboardRead) -> str`, `to_json(LeaderboardRead) -> str`. Route `GET /api/export`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_export.py
import json as jsonlib

from app.export import to_json, to_markdown
from app.schemas import LeaderboardEntry, LeaderboardRead


def _entry(title, elo, tier, tags):
    return LeaderboardEntry(
        id=1, title=title, media_type="movie", poster_url=None,
        elo_rating=elo, match_count=1, tier=tier, tags=tags,
    )


def test_to_markdown_formats_table():
    board = LeaderboardRead(ranked=[_entry("Dune", 1850, "S", ["scifi"])], not_experienced=[])
    md = to_markdown(board)
    assert "| 1 | Dune | movie | 1850 | S | scifi |" in md


def test_to_json_only_includes_ranked():
    board = LeaderboardRead(
        ranked=[_entry("Dune", 1850, "S", ["scifi"])],
        not_experienced=[_entry("Unseen", 1500, "B", [])],
    )
    data = jsonlib.loads(to_json(board))
    assert len(data) == 1
    assert data[0]["title"] == "Dune"


def test_export_endpoint_markdown(auth_client):
    auth_client.post("/api/media", json={"title": "Dune", "media_type": "movie", "tags": ["scifi"]})
    resp = auth_client.get("/api/export", params={"format": "markdown"})
    assert resp.status_code == 200
    assert "Dune" in resp.text


def test_export_endpoint_json(auth_client):
    auth_client.post("/api/media", json={"title": "Dune", "media_type": "movie", "tags": ["scifi"]})
    resp = auth_client.get("/api/export", params={"format": "json"})
    assert resp.status_code == 200
    assert resp.json()[0]["title"] == "Dune"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_export.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.export'`

- [ ] **Step 3: Write `app/export.py`**

```python
import json

from app.schemas import LeaderboardRead


def to_markdown(leaderboard: LeaderboardRead) -> str:
    lines = ["| Rank | Title | Media Type | Elo | Tier | Tags |", "|---|---|---|---|---|---|"]
    for rank, entry in enumerate(leaderboard.ranked, start=1):
        media_type = entry.media_type.value if hasattr(entry.media_type, "value") else entry.media_type
        lines.append(
            f"| {rank} | {entry.title} | {media_type} | "
            f"{entry.elo_rating:.0f} | {entry.tier} | {', '.join(entry.tags)} |"
        )
    return "\n".join(lines)


def to_json(leaderboard: LeaderboardRead) -> str:
    return json.dumps(
        [
            {
                "rank": rank,
                "title": e.title,
                "media_type": e.media_type.value if hasattr(e.media_type, "value") else e.media_type,
                "elo_rating": e.elo_rating,
                "tier": e.tier,
                "tags": e.tags,
            }
            for rank, e in enumerate(leaderboard.ranked, start=1)
        ],
        indent=2,
    )
```

- [ ] **Step 4: Write `app/routers/export.py`**

```python
from fastapi import APIRouter, Depends, Response
from sqlmodel import Session

from app.db import get_session
from app.export import to_json, to_markdown
from app.leaderboard import build_leaderboard
from app.models import MediaType, User
from app.security import get_current_user

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("")
def export_leaderboard(
    format: str = "json",
    media_type: MediaType | None = None,
    tag: str | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    leaderboard = build_leaderboard(session, user.id, media_type, tag)
    if format == "markdown":
        return Response(content=to_markdown(leaderboard), media_type="text/markdown")
    return Response(content=to_json(leaderboard), media_type="application/json")
```

- [ ] **Step 5: Wire the router into `app/main.py`**

Add to the imports: `from app.routers import auth, export, leaderboard, matchup, media`
Add: `app.include_router(export.router)`

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && pytest tests/test_export.py -v`
Expected: PASS (4 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/export.py backend/app/routers/export.py backend/app/main.py backend/tests/test_export.py
git commit -m "feat: add Markdown/JSON export endpoint"
```

---

### Task 13: Full-flow integration test

**Files:**
- Test: `backend/tests/test_integration_flow.py`

**Interfaces:**
- Consumes: every router from Tasks 4, 7, 10, 11, 12. No new production code — this task only adds a capstone test confirming the whole backend works together.

- [ ] **Step 1: Write the test**

```python
# backend/tests/test_integration_flow.py
def test_full_flow_register_to_export(client):
    client.post("/api/auth/register", json={"username": "flow", "password": "secret123"})
    client.post("/api/auth/login", json={"username": "flow", "password": "secret123"})

    for title in ["A", "B", "C"]:
        client.post("/api/media", json={"title": title, "media_type": "book", "tags": ["fiction"]})

    pair = client.get("/api/matchup").json()["items"]
    resp = client.post(
        "/api/matchup/result",
        json={"result": "winner", "winner_id": pair[0]["id"], "loser_id": pair[1]["id"]},
    )
    assert resp.status_code == 200

    board = client.get("/api/leaderboard").json()
    assert len(board["ranked"]) == 3

    export_resp = client.get("/api/export", params={"format": "json"})
    assert len(export_resp.json()) == 3
```

- [ ] **Step 2: Run the full test suite**

Run: `cd backend && pytest -v`
Expected: PASS — every test file from Tasks 1-13 passes (≈30 tests total).

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_integration_flow.py
git commit -m "test: add end-to-end backend integration flow"
```
