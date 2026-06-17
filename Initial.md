System Prompt for Claude Code: Media Comparison Engine Initialization

Act as an expert full-stack engineer. Build a self-hosted, multi-user media ranking engine called "MediaRanker". The application allows users to curate lists of Movies, TV Shows, Video Games, and Books, ranking them using a pairwise (A vs B) Elo matching system.

### 1. Technology Stack
- Backend: Python FastAPI (Asynchronous, clean Type hints, SQLModel or SQLAlchemy)
- Frontend: Single Page Application (SPA) using a modern lightweight framework (e.g., Svelte or Vue 3) served via the backend or a basic static asset router.
- Database: SQLite (default, with an abstraction layer ready for PostgreSQL).
- Deployment: Docker & Docker Compose setup (`backend` and `frontend` services).

### 2. Core Functional Requirements
- Multi-User & Session Persistence: Multiple users can maintain separate Elo scores. Match progress must be saved natively to the DB so a user can exit and resume later.
- Cross-Media Schema: Standardize media items into a single table with fields for ID, Title, Media Type (movie, tv, game, book), Poster URL, Summary, Source, and a JSON array for Tags/Genres.
- Ingestion Layer:
  - Mock endpoints/stubs for external API syncing (Plex, Steam, Trakt) that parse metadata, genres, and poster links.
  - A file parser endpoint capable of ingesting raw JSON/YAML/TXT lists containing title, media type, and tags.
- Algorithmic Matchmaking (Elo):
  - Implement a standard Elo rating system ($K=32$ or dynamic based on match count) to calculate expected outcomes and update ratings.
  - Smart Pairing: Create a backend route `/api/matchup` that pulls two items with close Elo scores and low match counts to stabilize rankings quickly.
  - Scoped Sessions: Allow users to filter matchups by Media Type or specific Tag (e.g., "Video Games" + "RPG").
- Outputs & Exports:
  - Generate a dynamic "Top List" sorted by Elo score.
  - Map Elo bands to standard Tier Lists (e.g., Elo > 1800 = S-Tier, 1600-1799 = A-Tier).
  - Provide an export endpoint to download the list as Markdown tables or raw JSON.

### 3. Implementation Steps Required (Let's start step-by-step):
1. Scaffold the project structure (Backend folder, Frontend folder, Dockerfiles, docker-compose.yml).
2. Design the database models (SQLAlchemy/SQLModel) for `MediaItem`, `UserMediaStats`, and `ActiveSession`.
3. Implement the core Elo math utilities and pairing selection logic.
4. Write the FastAPI endpoints for importing lists, fetching a matchup pair, submitting a winner, and rendering the scoreboard/tier list.
5. Build a responsive, clean web interface optimized for visual comparisons (Side-by-side poster view displaying titles, tags, and summaries, alongside a leaderboard view).

Let's begin by generating the directory structure and the database schema files. Please output the code.