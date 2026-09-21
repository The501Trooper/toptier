# MediaRanker — Repair Backlog

Open work found while testing the running app in a browser on 2026-09-18.
Each entry records the symptom, the root cause, where it lives, and a
suggested fix, so the task can be picked up without re-investigating.

Fixed already, not repeated here: the 204 delete-collection parse failure,
the missing `collection_id` on nav-rail exports, and swallowed rename/delete
errors (commit `e083f6c`); the whole UI consistency effort (see
`docs/superpowers/specs/2026-09-18-ui-consistency-design.md`).

**Everything previously listed is now fixed.** Entries are kept, marked DONE,
because the reasoning is worth having when the same class of bug recurs. Open
work is the two book integrations at the end.

Priority is about user impact, not effort:
**P1** data loss or a dead end · **P2** visible breakage · **P3** polish.

---

## DONE — P1 — Deleting a collection has no confirmation

**Symptom.** One click on `Delete` in Collections destroys a collection and
every rating in it. There is no confirmation, no undo, and no toast. The
`Movies` collection currently holds 2110 items and sits one stray click away
from deletion.

**Where.** `frontend/src/views/CollectionsView.vue` — the `Delete` button in
the collection row calls `removeCollection(collection.id)` directly.

**Root cause.** The destructive action was wired with the same weight as
`Rename`.

**Suggested fix.** An inline two-step confirm on the row: the first click
swaps the button for `Confirm delete?` / `Cancel`, which reverts on blur or
after a few seconds. Prefer this over `window.confirm()` — a native modal
blocks the page and breaks browser-driven testing. Name the item and its
size in the confirm text ("Delete Movies and 2110 ratings?"), since the
count is what makes the consequence legible.

**Verify.** First click must not issue a `DELETE`; only the second does.

---

## DONE — P1 — A brand-new user lands on a dead end

**Symptom.** A newly registered user sees an empty Matchup screen: an empty
collection dropdown, no items, no error, no instruction. Nothing tells them
a collection must exist before anything works.

**Where.** `frontend/src/stores/collections.js` (`load()` leaves
`selectedId` null when the list is empty), `frontend/src/stores/matchup.js`
(`loadMatchup()` returns early, leaving `items: []` and `error: ''`), and
`frontend/src/views/LeaderboardView.vue` (`load()` returns early).

**Root cause.** Both views handle "collection selected but empty" — that
path shows a correct message — but neither handles "no collection at all."
The early return leaves the error string empty, so the template renders a
blank region.

**Confirmed.** `GET /api/collections` returns `[]` for a fresh account
(checked directly against the API). The front-end path was traced in code,
not driven in a browser, because that needs a password entry.

**Suggested fix.** Either auto-create a first collection at registration, or
give both views an empty state that links to Collections. Auto-creating is
friendlier but picks a media type on the user's behalf; the empty state is
honest and smaller. Recommend the empty state, with the Collections link as
the primary action.

**Verify.** Register a new account, land on Matchup, see a real next step.

---

## DONE — P2 — Collection selection resets on page reload

**Symptom.** Pick a collection, press F5, and you are back on the first one.
In-app navigation keeps the choice; a reload loses it.

**Where.** `frontend/src/stores/collections.js` — `selectedId` is in-memory
Pinia state with no persistence.

**Suggested fix.** Persist `selectedId` to `localStorage` on select and
rehydrate in `load()`, validating that the stored id still exists in the
fetched list (a deleted collection must not leave a dangling selection).

**Verify.** Select a non-default collection, reload, and it holds. Delete
the selected collection, reload, and it falls back cleanly.

---

## DONE — P2 — Deleting a collection orphans its media items

**Symptom.** `MediaItem` rows outlive the collection that held them. After
deleting a 4-item test collection, all 4 items remained in `mediaitem` with
no `collectionitem` referencing them.

**Where.** `backend/app/collections_service.py:41` — `delete_collection()`
deletes the `CollectionItem` rows and the `Collection`, never the
`MediaItem` rows.

**Root cause.** `MediaItem` is a shared catalog keyed independently of
collections, so deletion has no obvious owner. That is a reasonable design;
what is missing is any reclamation path, so orphans accumulate silently.

**Suggested fix.** Decide the intent first. If `MediaItem` is a true shared
catalog, orphans are cache and want a cleanup routine plus a count exposed
somewhere. If items belong to the collection that imported them, delete any
`MediaItem` left with no `CollectionItem` inside `delete_collection()`.
Recommend the latter — nothing in the app currently browses the catalog
independently of a collection.

**Also check** `ActiveSession` rows, which carry a `collection_id` and are
not cleaned up either.

**Verify.** A test asserting zero orphaned `MediaItem` rows after deleting a
collection that owns items.

---

## DONE — P3 — Tag filter has no discovery

**Symptom.** The `Tags` control is a free-text box. You must already know a
tag's exact spelling; a typo silently returns nothing.

**Where.** `frontend/src/components/TagFilterChip.vue`.

**Root cause.** Deliberate, per the wireframe spec (§5.3) — single-select,
because the backend takes one `tag` param. Discovery was never added.

**Suggested fix.** A `GET /api/tags?collection_id=` endpoint returning
distinct tags for the collection, feeding a datalist or combobox. Backend
work; keeps the single-select contract.

---

## DONE — P3 — One dead poster URL

**Symptom.** `The Matrix` renders as broken-image alt text on the
leaderboard; other posters load.

**Root cause.** A stored `poster_url` that no longer resolves. A data
problem, not a code one — but there is no fallback, so one bad URL shows raw
alt text instead of the placeholder that items without posters get.

**Suggested fix.** An `@error` handler on poster `<img>` tags that swaps in
the existing placeholder. Fixes this item and every future dead link.

**Where.** `LeaderboardListRow.vue`, `LeaderboardTierRow.vue`,
`MatchupCard.vue`.

---

## DONE — UI inconsistency

Delivered: a base element layer, a `src/ui/` primitive layer, `CollectionPicker`,
all views refactored onto them, `frontend/UI_CONVENTIONS.md`, and a CI guardrail
(`frontend/tests/design-system.spec.js`) that fails the build on drift. Spec:
`docs/superpowers/specs/2026-09-18-ui-consistency-design.md`.

---

## DONE — P3 — No layout-regression coverage

**Symptom.** Nothing tests how the UI *looks*. During the consistency refactor a
button lost `align-self: flex-start` and stretched to full width; 61 passing
tests, three task reviews and a whole-branch review all missed it. It was caught
only by comparing screenshots by eye.

**Root cause.** The suite asserts behavior and structure, never rendered layout.

**Fixed** in `frontend/e2e/`, run by the `e2e` CI job. Deliberately geometry
assertions rather than the screenshot baselines suggested here: every layout
bug this project shipped was a geometry bug, and geometry states the intent
("the poster is 2:3", "both candidates fit above the fold") without
per-platform image baselines that need re-approving on every deliberate
change. Each assertion was checked by reintroducing the regression it covers.

**Note.** The guardrail added in the consistency work catches *drift* (raw
colors, bare controls, unused primitives) but by design says nothing about
whether a layout still looks right.

---

## DONE — P3 — Export dropdown item alignment

**Symptom.** In the nav-rail export menu, "Copy ranked list to clipboard" renders
centered while the two export links above it stay left-aligned.

**Root cause.** `UiButton` uses `display: inline-flex; justify-content: center`,
whereas the rule it replaced set `text-align: left`.

**Suggested fix.** One declaration on `.export-item` in `NavRail.vue`. Purely
cosmetic; noted so it is not rediscovered as a mystery.

---

## Coverage note (2026-09-18)

Every `.vue` file under `frontend/src/` now has tests: 118 frontend and 116
backend. `ImportView`, `LoginView`, `NavRail`, the leaderboard rows and
`UiCard` had none before, and `ImportView` in particular is the file that
nearly broke twice during the consistency refactor.

Writing those tests surfaced a latent fragility worth remembering.
`ImportView`'s handlers read fields as `form.title` / `form.tags`, which
only resolves because a named control shadows `HTMLFormElement`'s own
properties. A field named `action`, `submit` or `title` collides with a real
form member, and the behaviour does not exist outside a browser at all — so
those handlers were untestable. They now use `form.elements.namedItem()`.

---

## P2 — Hardcover integration (books)

**Why.** `book` is a supported media type with Open Library enrichment, but
there is no connector — a books library offers only file import and manual
add. Hardcover is the actively-maintained Goodreads alternative and has a
free GraphQL API: <https://docs.hardcover.app/api/getting-started/>. A token
is generated from the account settings page, and the API is the same one
their own web and mobile apps use.

**Shape.** This is the Steam integration again, so follow it closely:

- `HardcoverConnection` model mirroring `SteamConnection` — per-user token,
  falling back to a `HARDCOVER_API_KEY` server setting so a single-user
  deployment need not paste one into the UI.
- `app/ingestion/hardcover_client.py` alongside `steam_client.py`: one
  GraphQL query for the authenticated user's books, with a distinct error for
  a rejected token.
- A mapper to `MediaItem`: title, author into tags, cover image into
  `poster_url`, description into `summary`.
- `POST/GET/DELETE /api/integrations/hardcover/connection` plus
  `POST /api/ingest/hardcover`.
- A Hardcover card in `ImportView`, gated to `book` libraries by the existing
  `SOURCE_MEDIA_TYPES` map.

**Worth deciding first.** Hardcover tracks reading status (read / currently
reading / want to read). That maps onto the played/unplayed tagging the Steam
import uses, and is what makes the tag filter useful on a books collection —
titles you have not read cannot be meaningfully ranked against each other.

**Verify.** Tests mock the GraphQL endpoint with `respx`, as the Steam tests
do; then one real import.

---

## P2 — Goodreads CSV import (books)

**Why.** Goodreads is the obvious second source, but **its API is gone** —
new developer keys stopped being issued on 8 December 2020 and the public
API was retired, so there is nothing to integrate against. Confirmed at
<https://www.goodreads.com/topic/show/21788520-api-deprecation>. Do not spend
time looking for a key.

**What still works.** Goodreads exports the full library as CSV from *My
Books → Import/Export → Export Library*. The app already has a file-import
path; it just does not parse CSV.

**Shape.**

- `parse_csv_list` in `app/ingestion/file_parser.py`, beside the existing
  JSON/YAML/TXT parsers, plus `.csv` in the `ingest_file` route's dispatch
  and in the dropzone's accepted types.
- Map the Goodreads columns: `Title` → title, `Author` → a tag, `Bookshelves`
  → tags, `Exclusive Shelf` (read / currently-reading / to-read) → the same
  read/unread tagging as above.
- Fall back to generic `title,media_type,tags` columns so the parser is not
  Goodreads-only.

**Worth considering.** The export carries `My Rating` (1-5). Seeding Elo from
it — rather than starting every book at 1500 — would make a large import
immediately useful instead of requiring hundreds of matchups first. That is a
change to rating semantics, so decide it deliberately rather than in passing.

**Verify.** A parser test against a real Goodreads export header row,
including the quoted-comma case that trips naive CSV splitting.
