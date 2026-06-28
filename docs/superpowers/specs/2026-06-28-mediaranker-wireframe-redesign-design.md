# MediaRanker — Wireframe Visual Redesign Spec

Date: 2026-06-28
Source: `design_handoff_mediaranker/README.md` (Claude-design wireframe handoff, screens 01–06), reconciled against the existing implementation from `2026-06-17-mediaranker-design.md`.

## 1. Overview

The frontend (`frontend/src/`) is functionally complete (login, matchup, leaderboard, import) but entirely unstyled — no CSS exists anywhere in the app. A wireframe handoff bundle provides a full dark-themed visual design (layout, component inventory, tokens) for six screens. This spec covers **restyling and extending the existing Vue 3 SPA to match that design**, without changing the backend's data model or core behavior except where explicitly noted in §6.

This is a frontend-only spec. No backend files change.

## 2. Scope

Full redesign, in one pass:

- A global design-token stylesheet (colors, type, spacing, radii) per the wireframe.
- Persistent nav rail (desktop) that collapses to a bottom tab bar (mobile), replacing the current unstyled `NavBar`.
- Restyled `MatchupCard` and `TierBadge` components.
- New `SegmentedControl` and `TagFilterChip` components, shared by Matchup and Leaderboard filter bars.
- Restyled `LoginView` (keeping real password auth — see §6).
- Restyled `MatchupView` with VS divider, control bar, and keyboard shortcuts (`←`/`→`/`S`).
- A "haven't experienced" affordance as a small red secondary button beside "Choose" (see §6).
- `LeaderboardView` rebuilt with a Tiers/List toggle over two new row renderers (`LeaderboardTierRow`, `LeaderboardListRow`), including an optional "Not interacted with" tier row (see §6).
- Restyled `ImportView` (dropzone, paste box, connector cards, plus the existing manual-add form, kept and restyled though it isn't in the wireframe).

Out of scope (see §7): passwordless multi-user login, true multi-user quick-switch, multi-tag matchup filtering, real Plex/Steam/Trakt integrations, an import preview screen.

## 3. Architecture

- **No new dependencies.** Plain CSS via scoped `<style>` blocks per component/view, plus one global stylesheet (`frontend/src/styles/tokens.css`) imported once in `main.js`. Fonts (Space Grotesk, JetBrains Mono) loaded via a Google Fonts `<link>` in `index.html`.
- **Responsive breakpoint:** a single CSS breakpoint at `768px`. The nav rail and bottom tab bar are the same component (`NavRail.vue`) with a media query that switches its layout — no JS-driven viewport detection.
- **No new state libraries.** View-state like the Leaderboard's Tiers/List toggle is a local `ref`, not a store field (it's not data, just a presentation choice over already-fetched data).

## 4. Design Tokens

Defined as CSS custom properties on `:root` in `frontend/src/styles/tokens.css`, taken directly from the handoff README:

```css
:root {
  /* surfaces */
  --bg-page: #15171c;
  --bg-rail: #0f1115;
  --bg-panel: #171a21;
  --bg-raised: #1c1f27;
  --bg-raised-2: #222733;
  --bg-input: #0f1115;

  /* borders */
  --border-hairline: rgba(255, 255, 255, 0.07);
  --border-button: rgba(255, 255, 255, 0.12);

  /* text */
  --text-primary: #e7e9ee;
  --text-muted: #9aa0ae;
  --text-faint: #6b7280;
  --text-faint-2: #5b6170;
  --text-on-accent: #0f1115;

  /* accent */
  --accent: #3fd0a2;
  --accent-tint: rgba(63, 208, 162, 0.14);
  --accent-text: #7ee7c4;

  /* tier colors (S/A/B/C from wireframe; D added — not in the 4-tier mock) */
  --tier-s: #e0b341;
  --tier-a: #5bd3a0;
  --tier-b: #5aa9e6;
  --tier-c: #b78be0;
  --tier-d: #6b7280;

  /* not-interacted-with (red, new — not in wireframe palette) */
  --danger: #e0615a;
  --danger-tint: rgba(224, 97, 90, 0.14);
  --danger-text: #f0928c;

  /* tag chip (blue) */
  --tag-bg: rgba(90, 169, 230, 0.16);
  --tag-border: rgba(90, 169, 230, 0.4);
  --tag-text: #9ccbf2;

  /* type */
  --font-display: 'Space Grotesk', system-ui, sans-serif;
  --font-body: system-ui, sans-serif;
  --font-mono: 'JetBrains Mono', monospace;

  /* radii */
  --radius-chip: 8px;
  --radius-card: 14px;
  --radius-card-lg: 16px;
}
```

`--danger*` is a new addition beyond the wireframe palette (the wireframe never depicted a "not interacted with" affordance), chosen to read clearly as a negative/exclude action against the dark palette while staying visually distinct from the accent green and the tag-chip blue.

## 5. Components

### 5.1 `NavRail.vue` (replaces `NavBar.vue`)
- Desktop (≥768px): fixed 208px left column. Brand lockup top; `Matchup` / `Leaderboard` / `Import` nav items (active = accent tint + accent text); spacer; session footer (current username + "Switch user" button that calls `auth.logout()` and routes to `/login` — there is no backend multi-user quick-switch endpoint, so this is a relogin, not an instant switch); `Export ▾` dropdown (Markdown / JSON / "Copy ranked list to clipboard", calling the existing `/api/export`).
- Mobile (<768px): same component renders as a fixed bottom tab bar with the same three routes (no session/export footer — those move into... nowhere; out of scope to relocate them on mobile, acceptable per README which only specifies the three tabs for the mobile nav).

### 5.2 `SegmentedControl.vue`
- Props: `modelValue`, `options: [{ value, label }]`. Emits `update:modelValue`. Pill group, active segment filled accent/`--text-on-accent`, inactive `--text-muted`. Used for the media-type filter in both Matchup and Leaderboard.

### 5.3 `TagFilterChip.vue`
- Props: `tag: string | null`. Emits `clear`. Renders nothing if `tag` is null; otherwise a single removable chip (`--tag-bg`/`--tag-border`/`--tag-text`) plus a `Tags ▾` trigger that opens a plain `<select>`/text input to set the tag (reusing whatever minimal input the views already use). **Single-select**, because `GET /api/matchup` and `GET /api/leaderboard` both take one `tag: str | None` — the wireframe's multi-chip row is not implemented since it has no backend support, and adding multi-tag filtering is out of scope here.

### 5.4 `MatchupCard.vue` (restyle, behavior change)
- Visual: poster (or `--bg-raised` placeholder with media-type label) top, 300px tall; metadata block below (title, media-type chip, tag chips, summary); full-width "Choose" button (filled accent when hovered/selected, accent-outline otherwise).
- **New:** a small secondary button next to/under "Choose", styled with `--danger`/`--danger-tint`/`--danger-text`, labeled "Haven't seen/played this". Clicking it calls the existing `not-experienced` emit — already wired to `PATCH /api/media/{id}/stats {not_experienced: true}` via the matchup store, which already excludes the item from future pairings (`pairing.py` filters `not stats.not_experienced`) server-side. No backend change.
- Card click still fires `pick` (kept as secondary affordance per the original plan) — `@click.stop` on both buttons prevents double-firing, as already implemented.

### 5.5 `TierBadge.vue` (restyle only)
- Same props/classes (`tier-s/a/b/c/d`) — just maps to `--tier-*` custom properties instead of being unstyled. No new `tier-not-interacted` class on this component; the "not interacted with" grouping is a leaderboard-level concept (§5.6), not a tier value `get_tier()` ever returns.

### 5.6 `LeaderboardTierRow.vue` (new)
- Props: `tierLetter`, `entries`. Renders the tier-label block (letter + Elo-floor caption) + horizontal scrollable track of poster thumbnails (78px, 2:3), rank badge on top-3 thumbnails in the S row only (per wireframe).
- **New "Not interacted with" row:** rendered after the C row when `leaderboard.not_experienced.length > 0`, behind a collapsed-by-default toggle ("Show N not interacted with ▾") in `LeaderboardView`. When expanded, renders via the same `LeaderboardTierRow` component but with `tierLetter` replaced by a label slot ("Not interacted with") styled with `--danger-tint`/`--danger`/`--danger-text` instead of a real tier color, and no rank badges or Elo-floor caption (these items have no rank — they're explicitly excluded from Elo comparison).

### 5.7 `LeaderboardListRow.vue` (new)
- Props: `entry`, `rank`. Renders rank number, 38×56 poster thumb, title + type/genre subline, `TierBadge`, right-aligned Elo (`JetBrains Mono`). The not-interacted-with items are **not** shown in the List view — list view is rank-ordered by Elo, and these items have none; they remain a tier-row-only, opt-in section per the requirement that they "should have an optional row" (singular, tier-list-specific). This is a deliberate asymmetry between the two leaderboard variants, called out here so it isn't mistaken for a bug.

### 5.8 `LoginView.vue` (restyle only, no behavior change)
- Centered ~470px dark card per wireframe (brand lockup, "self-hosted · no account needed" caption, heading), but the body is the existing username/password form (two `<input>`s + submit + login/register toggle), not the wireframe's tap-grid — confirmed with the user: keep real password auth, just restyle the card around it.

### 5.9 `ImportView.vue` (restyle, layout regroup)
- Dropzone (dashed border, "Drop a file or browse", accepted-types caption) wired to the existing file-upload `<input type="file">` + the existing default-media-type select, just restyled and re-laid-out to look like the dropzone instead of a bare form.
- Paste box: out of scope to add (the existing upload flow takes a file input, not a paste textarea, and the backend's `/ingest/file` endpoint expects a multipart file — adding a paste-to-file-blob path is a small but real behavior addition I'm deliberately not including here since it wasn't asked for; flagging it as a candidate for a follow-up).
- Connector cards (Plex/Steam/Trakt) restyled from the existing three buttons; Trakt gets a `soon` badge and is disabled (matches its actual unimplemented status — `runConnector('trakt')` already exists in the store but there's no `trakt` ingestion route, so disabling it now avoids the existing button calling a dead endpoint and surfacing a raw 404).
- Manual-add form: kept (not in wireframe scope) and restyled to the same card language so the screen doesn't look like two different apps stitched together.

## 6. Decisions Made With the User

- **Login stays password-based.** The wireframe's passwordless 2×2 tap-grid is not built; restyle the real form instead. (No backend change.)
- **"Haven't experienced" is a visible small red button**, not a demoted text link — sits beside/under "Choose" on every `MatchupCard`.
- **No backend changes are required** for the not-experienced behavior: `pairing.py` already excludes `not_experienced` items from future matchups, and `leaderboard.py` already returns them in a separate `not_experienced` list. This spec only surfaces that existing data: an optional, collapsed-by-default "Not interacted with" row in the **tier-row leaderboard view only** (not the list view).

## 7. Out of Scope

- Passwordless / tap-grid login and true instant multi-user session switching (no backend support; switching users means logging out and back in).
- Multi-tag (chip-row) filtering on Matchup/Leaderboard — backend takes a single `tag` param.
- Real Plex/Steam/Trakt integrations — connectors remain stubs/disabled as today.
- An import "Parse & preview" table — the wireframe README itself flags this as "not yet wireframed."
- A paste-to-import text box — would require a new backend code path; not requested.

## 8. Testing

- New: `SegmentedControl.spec.js` — active option reflects `modelValue`, clicking an option emits `update:modelValue` with the right value.
- New: `LeaderboardView` toggle test — given the same fetched leaderboard data, switching Tiers↔List renders `LeaderboardTierRow`s vs `LeaderboardListRow`s respectively, and the not-interacted-with row only appears in Tiers view and only after being expanded.
- Updated: `MatchupCard.spec.js` — add a case asserting the new red button still emits `not-experienced` without also emitting `pick` (extends the existing `@click.stop` test, doesn't replace it).
- `TierBadge.spec.js` unchanged (same props/classes, only CSS changes).
- No automated tests for pure CSS/responsive layout (nav rail ↔ bottom tabs, card stacking) — verified manually by resizing the dev server viewport, consistent with this project's existing manual-verification pattern for view-level behavior.

## 9. Files Touched

```
frontend/
  index.html                          (modify — Google Fonts link)
  src/
    main.js                           (modify — import tokens.css)
    styles/tokens.css                 (new)
    App.vue                           (modify — render NavRail)
    components/
      NavRail.vue                     (new, replaces NavBar.vue)
      SegmentedControl.vue            (new)
      TagFilterChip.vue               (new)
      MatchupCard.vue                 (modify — restyle + red button)
      TierBadge.vue                   (modify — restyle only)
      LeaderboardTierRow.vue          (new)
      LeaderboardListRow.vue          (new)
    views/
      LoginView.vue                   (modify — restyle only)
      MatchupView.vue                 (modify — restyle + keyboard shortcuts + filter bar)
      LeaderboardView.vue             (modify — Tiers/List toggle, not-interacted-with row)
      ImportView.vue                  (modify — restyle/regroup)
  tests/
    SegmentedControl.spec.js          (new)
    LeaderboardView.spec.js           (new)
    MatchupCard.spec.js               (modify)
```

`frontend/src/components/NavBar.vue` is deleted once `NavRail.vue` replaces it.
