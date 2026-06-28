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

docker-compose up -d --build
```

The app is available at http://localhost:8080.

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
