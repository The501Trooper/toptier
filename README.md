# MediaRanker

A media comparison and ranking app: pairwise matchups feed an Elo rating that produces a tiered leaderboard across your movies, shows, and games.

## Stack

- **Backend**: FastAPI + SQLModel, SQLite storage, JWT auth
- **Frontend**: Vue 3 + Vite + Pinia, served via Nginx in production
- **Deployment**: Docker Compose (backend + frontend services)

## Quickstart (Docker)

```bash
cp .env.example .env
# edit .env and set JWT_SECRET to a long random string
# the provider API keys (TMDB/OMDB/TVDB/RAWG/STEAMGRIDDB) are optional
# set TOPTIER_PORT if 8080 is taken

docker-compose up -d --build
```

The app is available at `http://localhost:<TOPTIER_PORT>` (default 8080).

## Backups

The Settings page downloads a per-user backup: a JSON file holding every
collection, sub-collection and rating, with each title's metadata so it
restores onto a fresh install. Restoring adds the backup's collections next to
the existing ones and never overwrites anything. Integration connections
(Plex, Steam) are left out, since they hold access tokens.

## Poster cache

Posters are downloaded the first time they're shown and kept in
`POSTER_CACHE_DIR` (`/data/posters` in Docker, on the same volume as the
database). The browser only ever loads them from the app, so a Plex token
never reaches the page. The Settings page shows the cache's size and can
remove unused posters or clear it entirely; anything removed is fetched again
on demand.

## Local development (without Docker)

### Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The dev server proxies `/api` requests to `http://localhost:8000`.

## Running tests

```bash
# backend
cd backend
pytest

# frontend
cd frontend
npm run test
```

### Layout tests

The unit suite runs in jsdom, which has no layout engine and reports every
element as 0x0 — so it cannot see a poster cropped to the wrong shape or a
card that grew to fill the viewport. Those run in a real browser against the
running stack:

```bash
docker-compose up -d            # the tests need the app running
cd frontend
npx playwright install chromium # first time only
npm run test:e2e
```

They assert geometry rather than comparing screenshots: the invariants are
things like "the poster is 2:3" and "both candidates fit above the fold",
which state the intent and avoid per-platform image baselines. Set
`E2E_BASE_URL` to point them somewhere other than `http://localhost:8080`.

Seeding creates a fixed `e2e-fixture` account with its own collection, so the
tests never depend on — or disturb — your own libraries.

## Project layout

```
backend/
  app/        # FastAPI app: routers, models, elo/pairing/tier logic, ingestion providers
  tests/      # pytest suite
frontend/
  src/        # Vue 3 app: views, components, stores, router, API client
  tests/      # vitest suite
docker-compose.yml
backend/Dockerfile
frontend/Dockerfile
```
