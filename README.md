# TopTier

**Rank everything you've watched, played and read, two at a time.**

TopTier is a self-hosted web app for building honest tier lists. Rather than
scoring a hundred titles out of ten, you answer one easy question over and
over: *which of these two did you like more?* Every answer updates an
[Elo rating](https://en.wikipedia.org/wiki/Elo_rating_system), and the ratings
sort your library into S, A, B, C and D tiers.

![Two movies side by side in a matchup](docs/screenshots/matchup.png)

## Features

- **Head-to-head matchups.** Pick a winner with a click or the arrow keys.
  You can undo a misclick, skip a pair, or set aside anything you haven't seen.
- **Tier lists that build themselves.** Ratings map to S–D tiers, with a
  ranked list view for the exact order. You can drag a title to move it by hand.
- **Movies, TV, games and books.** Each collection holds one kind of media and
  ranks it on its own. Sub-collections let you rank a subset, such as one
  director's films, and merge the order back.
- **Bring your library.** Import from Plex or Steam, search TMDB, RAWG or
  Open Library, upload a list file, or add titles by hand. Posters and
  summaries are filled in for you.
- **Keeps up with your watching.** A title you skipped returns to the
  rankings once Plex or Steam says you've watched or played it.
- **Multi-user.** Every account has its own collections and ratings.
- **Yours to keep.** Export a ranked list as Markdown or JSON, or download a
  full backup that restores onto any TopTier install.

## Screenshots

| Tier list | Ranked list |
| --- | --- |
| ![Movies tier list from S to D](docs/screenshots/leaderboard-tiers.png) | ![Ranked list with tiers and ratings](docs/screenshots/leaderboard-list.png) |
| **Games** | **Importing** |
| ![Video games tier list](docs/screenshots/leaderboard-games.png) | ![Import page with search, file upload and Plex](docs/screenshots/import.png) |

<p align="center">
  <img src="docs/screenshots/mobile-matchup.png" alt="A TV show matchup on a phone" width="260">
  <br><em>Works on phones too.</em>
</p>

## Quick start

You need [Docker](https://docs.docker.com/get-docker/) with Docker Compose.

```bash
git clone https://github.com/The501Trooper/toptier.git
cd toptier
cp .env.example .env
```

Open `.env` and set `JWT_SECRET` to a long random string, for example the
output of `openssl rand -hex 32`. Then start it:

```bash
docker compose up -d --build
```

Go to <http://localhost:8080>, create an account, make a collection, import
some titles and start ranking.

## Configuration

All settings live in `.env`.

| Variable | Required | Purpose |
| --- | --- | --- |
| `JWT_SECRET` | Yes | Signs login sessions. Use a long random value. |
| `TOPTIER_PORT` | No | Host port for the web UI. Defaults to `8080`. |
| `TMDB_API_KEY` | No | Posters and summaries for movies and TV, and title search. Recommended. |
| `OMDB_API_KEY` | No | Fallback metadata for movies. |
| `TVDB_API_KEY` | No | Fallback metadata for TV. |
| `RAWG_API_KEY` | No | Game metadata and game search. |
| `STEAMGRIDDB_API_KEY` | No | Game cover art. |
| `STEAM_API_KEY` | No | Default key for importing Steam libraries. Users can also enter their own. |

Every provider is optional. One without a key is skipped, and titles without
art show a placeholder. Books use Open Library, which needs no key.

## How the ranking works

- Every title starts at **1500**.
- After each pick, the winner gains and the loser loses points based on how
  surprising the result was. Beating a much higher-rated title is worth more.
- New titles move quickly at first, then settle. The adjustment shrinks after 5
  and again after 20 matchups.
- Each matchup pairs one of your least-compared titles with the title closest
  to it in rating, so every pick tells the app something new.

| Tier | Rating |
| --- | --- |
| S | above 1800 |
| A | 1600–1800 |
| B | 1400–1599 |
| C | 1200–1399 |
| D | below 1200 |

## Getting titles in

| Source | What it does |
| --- | --- |
| **Plex** | Connect a server with its URL and token, pick libraries, and import them. Watched status carries over. |
| **Steam** | Import a public Steam library by profile URL, vanity name or SteamID. |
| **Search** | Find titles on TMDB (movies, TV), RAWG (games) or Open Library (books) and add them. |
| **File** | Upload `.json`, `.yaml` or `.txt`. A text file has one title per line: `Title (Year) :: media_type :: tag1,tag2`. Bad lines are reported and skipped. |
| **Manual** | Add a single title with optional tags, poster and summary. |

Trakt import is not finished yet. It currently loads a bundled sample file.

## Your data

Everything is stored in one SQLite database on the `toptier-data` Docker
volume, next to a cache of downloaded posters.

- **Backups.** The Settings page downloads a JSON backup of your collections,
  sub-collections and ratings, including each title's details, so it restores
  onto a fresh install. Restoring adds collections beside your existing ones
  and never overwrites anything. Plex and Steam connections are left out
  because they hold access tokens.
- **Posters.** Posters are fetched once and served by TopTier itself, so your
  browser never contacts Plex directly and a Plex token never reaches the
  page. Settings shows the cache's size and can prune or clear it.

## Development

The backend is FastAPI with SQLModel. The frontend is Vue 3 with Vite and Pinia,
served by Nginx, which also proxies `/api` to the backend.

```bash
# Backend, on http://localhost:8000
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend, on http://localhost:5173 (proxies /api to :8000)
cd frontend
npm install
npm run dev
```

### Tests

```bash
cd backend && pytest            # API, ranking, imports, backups
cd frontend && npm run test     # components and stores (Vitest)
```

The layout tests run in a real browser against a running stack. They check
geometry, such as posters keeping a 2:3 shape and both matchup cards fitting
on screen, rather than comparing screenshots:

```bash
docker compose up -d
cd frontend
npx playwright install chromium   # first time only
npm run test:e2e                  # E2E_BASE_URL overrides http://localhost:8080
```

They use their own `e2e-fixture` account, so they never touch your collections.
CI runs all three suites on every push.

### Project layout

```
backend/app/       FastAPI routers, models, Elo, pairing and tiers, ingestion providers
backend/tests/     pytest suite
frontend/src/      views, components, Pinia stores, router, API client
frontend/tests/    Vitest suite
frontend/e2e/      Playwright layout tests
docs/              design specs, implementation plans and backlog
```

## Roadmap

- Book imports from Hardcover and Goodreads CSV exports
- A real Trakt import

## License

[MIT](LICENSE)

Movie and TV data and images come from [TMDB](https://www.themoviedb.org/).
This product uses the TMDB API but is not endorsed or certified by TMDB.
Game data comes from [RAWG](https://rawg.io/) and book data from
[Open Library](https://openlibrary.org/).
