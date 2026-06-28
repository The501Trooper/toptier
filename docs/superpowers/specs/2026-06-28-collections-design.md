# Collections (Libraries) Design

## Problem

MediaRanker currently keeps one flat, shared `MediaItem` catalog per media type, with a single rating (`UserMediaStats`) per user per item. There's no way to rank different subsets of a library independently — e.g. "all my Plex movies" vs. a small curated list — without them sharing the same Elo pool.

## Goals

- Let a user create named **Collections**, each scoped to a single medium (movie/tv/game/book).
- Each collection has its own independent ranking pool (Elo, match count) for the items it contains.
- The same underlying media item (title, poster, metadata) can belong to multiple collections, each with its own rating for that item.
- Import flows (Plex, Steam, Trakt, file upload, manual add) target a chosen collection — pick an existing one or create new inline.
- Existing data migrates automatically with zero manual cleanup.

## Non-goals

- A global, cross-collection Elo aggregate. A "global" view is just a collection containing everything; no separate global rating system is maintained.
- Mixed-media collections (a collection mixing movies and games). Each collection is single-medium, consistent with existing matchup logic which compares like-with-like.
- Settings page / connector management UI — covered by a separate spec.

## Data model

### `Collection` (new)
| field | type | notes |
|---|---|---|
| id | PK | |
| user_id | FK → User | owner |
| name | string | user-provided |
| media_type | enum | movie / tv / game / book — same enum as `MediaItem.media_type` |
| created_at | datetime | |

### `CollectionItem` (new — replaces `UserMediaStats`)
| field | type | notes |
|---|---|---|
| id | PK | |
| collection_id | FK → Collection | |
| media_item_id | FK → MediaItem | |
| elo_rating | int | default 1500 |
| match_count | int | default 0 |
| not_experienced | bool | default false |

Unique constraint on `(collection_id, media_item_id)`.

### `MediaItem` (unchanged structurally)
Remains the shared catalog: title, media_type, source, tags, external_ids, poster_url, summary. No longer carries a direct per-user rating relationship — that now lives on `CollectionItem`.

### `UserMediaStats` (removed)
Fully replaced by `CollectionItem`. See Migration below.

### `ActiveSession` (modified)
Gains a `collection_id` FK so the stored "current matchup pair" / active filters are scoped to the collection being ranked.

## Migration

One-time data migration, run automatically:

1. For each existing user, for each distinct `media_type` present in their `UserMediaStats` joins, create one `Collection` named after the type (e.g. "Movies", "Games").
2. For each existing `UserMediaStats` row, create a corresponding `CollectionItem` in that user's collection for that media type, copying `elo_rating`, `match_count`, `not_experienced`.
3. Drop `UserMediaStats`.

No data is lost; every existing rating ends up in exactly one collection and the app continues working immediately after migration with no manual user action.

## Behavior

### Collections view (new)
A new view listing the signed-in user's collections: name, media_type, item count. Supports create (name + media_type), rename, delete. Reachable from the nav alongside Matchup/Leaderboard/Import.

### Matchup & Leaderboard
Both gain a collection selector (scoped to the user's own collections). All matchup generation, Elo updates, and leaderboard queries operate only within the selected collection's `CollectionItem` pool.

### Sharing items across collections
Adding a title that already exists in the shared `MediaItem` catalog (matched by external_ids/title, as today) to a second collection reuses that `MediaItem` row and creates a new, independent `CollectionItem` — its own Elo line, unrelated to any rating that title has in other collections.

### Deletion
Deleting a collection deletes the collection and its `CollectionItem` rows. Underlying `MediaItem` rows are untouched regardless of whether anything else still references them — they simply remain in the shared catalog, used or not.

### Import flow (ImportView)
Every import action (Plex section import, Steam/Trakt fixture import, file upload, manual add) requires a target collection, chosen via:
- a dropdown of the user's existing collections, filtered to the medium implied by the source (e.g. a Plex movie-section import only offers movie collections), or
- an inline "create new collection" option (name only — medium is implied by the import source).

Imported items are upserted into the shared `MediaItem` catalog exactly as today; a `CollectionItem` is then created or reused for the chosen collection.

## Out of scope (separate Settings spec)

Connector connect/disconnect UI relocation, TMDB API key configuration, account settings (password/username). These do not block this spec — Collections works against whatever connection state already exists.
