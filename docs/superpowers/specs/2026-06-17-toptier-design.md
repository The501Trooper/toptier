# TopTier — Design Spec

Date: 2026-06-17
Source: `docs/initial-prompt.md`

## 1. Overview

A self-hosted, multi-user media ranking engine. Users curate lists of Movies, TV
Shows, Video Games, and Books and rank them via pairwise (A vs B) comparisons
that feed an Elo rating system. Each user keeps independent ratings against a
shared catalog of media items.

## 2. Scope

Full vertical slice, built in one pass:

- Multi-user auth
- Shared media catalog with three ingestion paths (mock connectors, file
  parser, manual add)
- Elo-based pairwise matchmaking with session resume
- Leaderboard / tier list with Markdown and JSON export
- Docker Compose deployment (backend + frontend services)

Out of scope for this spec (see [Section 12](#12-out-of-scope--future-work)).

## 3. Architecture

- **Backend**: FastAPI (async), SQLModel ORM, Alembic migrations, JWT auth.
  `DATABASE_URL` env var defaults to a local SQLite file; swappable to
  Postgres with no code changes since no SQLite-specific features are used.
- **Frontend**: Vue 3 + Vite SPA (Composition API, Vue Router, Pinia). Built
  into static assets and served by an Nginx container, which also
  reverse-proxies `/api/*` to the backend so the SPA and API are same-origin
  in the browser (no CORS configuration needed).
- **Database**: SQLite file stored in a named Docker volume mounted into the
  backend container.

## 4. Data Model

| Table | Key fields |
|---|---|
| `User` | id, username, password_hash, created_at |
| `MediaItem` | id, title, media_type (movie/tv/game/book), poster_url (nullable), summary (nullable), source (manual/plex/steam/trakt/file_import), tags (JSON list), external_ids (JSON, e.g. `{tmdb_id, rawg_id}`), created_at |
| `UserMediaStats` | id, user_id (FK), media_item_id (FK), elo_rating (default 1500), match_count (default 0), not_experienced (bool, default false), unique(user_id, media_item_id) |
| `ActiveSession` | id, user_id (FK, unique), media_type_filter (nullable), tag_filter (nullable), current_pair_item_ids (JSON, nullable), updated_at |

No separate match-history/audit-log table — `match_count` + `elo_rating` on
`UserMediaStats` is sufficient to drive the dynamic K-factor and smart
pairing; nothing in scope requires a full history of past comparisons.

## 5. Auth & Permissions

- `POST /api/auth/register {username, password}` — bcrypt-hashed via passlib.
- `POST /api/auth/login {username, password}` — issues a JWT set as an
  **httponly, SameSite=Lax cookie**. Since frontend and API are same-origin
  behind the Nginx proxy, this avoids exposing the token to JS/XSS while
  keeping CSRF risk low.
- `POST /api/auth/logout`
- `GET /api/auth/me` — current user info, used by the SPA on load.
- All other routes depend on a `get_current_user` dependency reading/
  validating the cookie; 401 if missing/invalid.
- **No role system.** Any authenticated user can import, add items, rank,
  and export. Ratings are always scoped to the acting user via
  `UserMediaStats`.

## 6. Elo & Matchmaking Algorithm

**Elo update** — standard formula, applied per matchup:

- Expected score: `E_A = 1 / (1 + 10^((R_B - R_A) / 400))`
- New rating: `R_A' = R_A + K * (S_A - E_A)`, where `S_A` is 1 for the winner,
  0 for the loser. No ties — every resolved matchup has a winner (the
  "haven't experienced it" path in [Section 8](#8-not-experienced-handling)
  is how a user opts out of judging a pair, rather than a tie).

**Dynamic K-factor** (per item, based on that item's `match_count` *before*
this match — modeled on chess's provisional-rating approach so new items
calibrate fast then stabilize):

- `match_count < 5` → K = 40
- `5 ≤ match_count < 20` → K = 20
- `match_count ≥ 20` → K = 10

**Smart pairing** (`GET /api/matchup`, scoped by the session's
`media_type`/`tag` filters):

1. If `ActiveSession.current_pair_item_ids` is already set, return that pair
   (resume-in-place — handles refresh/exit-without-submitting).
2. Otherwise, pull eligible `MediaItem`s for this user matching the filters,
   **excluding any item where `UserMediaStats.not_experienced = True`** for
   this user, lazily creating a `UserMediaStats` row (elo 1500, match_count
   0, not_experienced false) for any item the user hasn't rated yet.
3. Bias selection toward low `match_count` items first (so the whole catalog
   calibrates quickly): find the minimum `match_count` among eligible items,
   pick a random pivot from the items at that minimum, then pair it with
   whichever *remaining* eligible item (regardless of its own match_count)
   has the closest Elo rating to the pivot.
4. Store the chosen pair in `ActiveSession.current_pair_item_ids`.
5. If fewer than 2 eligible items exist for the current filters (e.g. an
   empty or nearly-empty catalog, or every matching item is flagged
   `not_experienced`), return a 404 with a message telling the user to
   broaden their filters or import more items.

## 7. Submitting a Result

`POST /api/matchup/result` takes a discriminated body:

- `{"result": "winner", "winner_id": int, "loser_id": int}` — validates the
  pair matches `ActiveSession.current_pair_item_ids`, updates both items'
  `elo_rating` and increments `match_count` for this user, clears
  `current_pair_item_ids`.
- `{"result": "not_experienced", "item_id": int}` — see
  [Section 8](#8-not-experienced-handling).

Either case clears `current_pair_item_ids` so the next `GET /api/matchup`
computes a fresh pair.

## 8. "Not Experienced" Handling

Either card in a matchup can be flagged "Haven't watched/read/played this"
instead of being judged a winner or loser:

- Sets `UserMediaStats.not_experienced = True` for that user+item. Leaves
  `elo_rating` and `match_count` untouched.
- The item is excluded from future smart pairing for that user while
  flagged (Section 6, step 2).
- `PATCH /api/media/{item_id}/stats {"not_experienced": false}` lets a user
  un-flag an item later (e.g. they finally watched it). It re-enters the
  pairing pool from wherever its rating last was — no data is reset.
- The leaderboard response includes a secondary `not_experienced` list
  alongside `ranked`, so flagged items remain visible and resettable
  instead of silently disappearing.

## 9. Ingestion Layer

**Mock connectors** (`POST /api/ingest/{plex|steam|trakt}`):

- Each loads a bundled fixture JSON (e.g.
  `app/ingestion/fixtures/plex_sample.json`) shaped like the real API's
  response, then runs it through a per-service **mapper function** that
  normalizes fields into `MediaItem`.
- Mappers extract **as much data as the fixture provides directly** —
  title, media_type, tags/genres, poster_url, summary, external_ids.
  Realistic Plex/Steam/Trakt payloads already carry posters and
  descriptions (Plex: `thumb`/`summary`; Steam: `header_image`/
  `short_description`; Trakt: `images`/`overview`), so connector-native data
  always takes priority over external lookups.
- Upserts on `(title, media_type, source)` so re-running a connector doesn't
  create duplicates.
- Fixture-loading and mapping are separate functions on purpose — swapping
  in a real HTTP call later means changing one function, not the contract.

**File parser** (`POST /api/ingest/file`, multipart upload):

- Supports `.json` (array of `{title, media_type, tags?}`), `.yaml`/`.yml`
  (same shape via `PyYAML.safe_load`), and `.txt`
  (`Title :: media_type :: tag1,tag2`, with a `default_media_type` form
  field for lines that omit it).
- Partial-success model: response is
  `{imported: [...], errors: [{line, reason}]}`.

**Manual add** (`POST /api/media`): title, media_type, tags, optional
poster_url, optional summary.

**Metadata enrichment (fill-gaps)**: after *any* ingestion path, an
`enrich_missing_metadata()` step runs and only fills `poster_url`/`summary`
if they are **still null** after source-provided mapping — it never
overwrites data the source already gave. Per media type, tries providers in
order, skipping any whose API key env var isn't set, stopping at first
success:

- movie → TMDb → OMDb
- tv → TMDb → TVDb
- game → SteamGridDB → RAWG
- book → Open Library (no key required)

Each provider call has a ~3s timeout; failure/timeout leaves the field null
(frontend falls back to a media-type placeholder image). File imports (which
never carry posters/summaries) always trigger this step; connector imports
only trigger it for the occasional fixture row missing those fields. For
batch imports, lookups run concurrently with a bounded semaphore (max 5
at a time).

## 10. API Surface

| Endpoint | Purpose |
|---|---|
| `POST /api/auth/register` | Create account |
| `POST /api/auth/login` / `POST /api/auth/logout` | Session cookie issue/clear |
| `GET /api/auth/me` | Current user info |
| `POST /api/ingest/plex` / `steam` / `trakt` | Fixture-based mock connectors |
| `POST /api/ingest/file` | Upload JSON/YAML/TXT list |
| `POST /api/media` | Manually add a single item |
| `GET /api/media?media_type=&tag=&search=` | Browse/search the shared catalog (paginated) |
| `GET /api/media/{id}` | Item detail |
| `PATCH /api/media/{id}/stats` | Update current user's stats for an item (e.g. reset `not_experienced`) |
| `GET /api/matchup?media_type=&tag=` | Get current/next pairing for this user; changing filters resets the in-progress pair |
| `POST /api/matchup/result` | Submit a winner result or a "not experienced" flag |
| `GET /api/leaderboard?media_type=&tag=` | `{ranked: [...], not_experienced: [...]}` for the current user |
| `GET /api/export?format=markdown\|json&media_type=&tag=` | Download ranked list |

No edit/delete endpoints for media items in v1.

## 11. Frontend (Vue 3 SPA)

**Structure**: Vue 3 + Vite, Vue Router, Pinia (`auth` store; `matchup` store
holding current pair + active filters).

**Views**:

1. **Login / Register**
2. **Matchup** (default landing page) — filter controls (media type, tag) at
   top; two cards side-by-side below (poster, title, summary excerpt, tags).
   Each card supports click-to-pick-winner and a secondary "Haven't
   watched/read/played this" action; either action loads the next pair in
   place.
3. **Leaderboard** — filterable/sortable table by media type & tag: rank,
   poster thumbnail, title, Elo, color-coded tier badge, match count.
   Includes a "Not yet experienced" section listing flagged items with a
   "Mark as experienced" reset button per row. Export (Markdown/JSON) is an
   action button here.
4. **Import** — "Connect" (buttons to trigger the Plex/Steam/Trakt mock
   connectors, showing import counts), "Upload file" (JSON/YAML/TXT picker +
   default-media-type selector for TXT), "Add manually" (title, media_type,
   tags, optional poster_url, optional summary).

**Nav**: top bar with Matchup | Leaderboard | Import | username/logout.

## 12. Tier Bands & Export

Tier bands are hardcoded constants in a config module, not user-configurable
in v1 (the source spec only gave two example thresholds; the rest fill in an
even split):

- S: Elo > 1800, A: 1600–1799, B: 1400–1599, C: 1200–1399, D: < 1200

Export (`GET /api/export?format=markdown|json`, same filters as the
leaderboard): Markdown produces a table (Rank, Title, Media Type, Elo, Tier,
Tags); JSON produces the equivalent array. Both only include `ranked` items,
not `not_experienced` ones.

## 13. Deployment

`docker-compose.yml` with two services, per the source spec:

- `backend`: `python:3.12-slim`, runs `uvicorn`, named volume mounting
  `/data` for the SQLite file, env vars for `JWT_SECRET`, `DATABASE_URL`
  (defaults to the SQLite path), and the poster-provider API keys
  (`TMDB_API_KEY`, `OMDB_API_KEY`, `TVDB_API_KEY`, `RAWG_API_KEY`,
  `STEAMGRIDDB_API_KEY` — all optional; missing ones just skip that
  provider).
- `frontend`: multi-stage build — `node:20-alpine` builds the Vue app,
  `nginx:alpine` serves the static output and reverse-proxies `/api/*` to
  `backend:8000`.
- `.env.example` checked in; real `.env` gitignored.
- Target environment: LAN/home server over plain HTTP. No reverse-proxy/TLS
  setup since this isn't exposed to the public internet.

## 14. Testing Strategy

- **Backend**: pytest. Pure unit tests for the Elo math (expected score,
  rating update, K-factor tiers) and the smart-pairing selection logic
  (including `not_experienced` exclusion). Integration tests via FastAPI's
  `TestClient` against a temp SQLite DB for auth, ingestion (using the
  bundled fixtures), the full matchup → result → Elo-updated flow, the
  not-experienced flag/reset flow, and export output. Poster-provider HTTP
  calls are mocked (`respx`/`unittest.mock`) to test the fallback waterfall
  without hitting real services.
- **Frontend**: Vitest + Vue Test Utils, scoped to critical components only
  (matchup card actions, tier badge mapping) — not full e2e, given this is a
  small self-hosted app.

## 15. Out of Scope / Future Work

Deferred deliberately (YAGNI), not because they're hard:

- Admin/curator roles — any authenticated user can manage the catalog.
- Real Plex/Steam/Trakt API integration — connectors are fixture-based mocks
  with swappable mapper functions.
- Match-history/audit log table.
- User-configurable tier band thresholds.
- Pre-generated matchup queues (vs. the stateless current-pair model).
- Full frontend e2e test coverage.
- Edit/delete endpoints for media items.
