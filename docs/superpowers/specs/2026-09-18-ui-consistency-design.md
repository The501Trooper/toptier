# MediaRanker — UI Consistency Design

Date: 2026-09-18
Follows: `2026-06-28-mediaranker-wireframe-redesign-design.md` (the wireframe
redesign this spec repairs the drift from) and `2026-06-28-collections-design.md`
(the work that introduced most of that drift).

## 1. Overview

The wireframe redesign gave the frontend a coherent visual language. The
Collections work that followed — seven commits, an entire new view, and a
collection selector added to three existing views — was built without a
visual spec, and drifted. The result is a UI that looks like two applications
stitched together: styled cards next to native browser widgets.

This spec covers **a shared UI primitive layer, the refactor of existing
views onto it, and an automated guardrail** that makes future drift fail the
build. Frontend-only. No backend files change, and no view behavior changes.

## 2. The Drift, Measured

Audited against the running app and the source on 2026-09-18:

- **`SegmentedControl.vue` is orphaned.** Built, styled, and unit-tested
  during the redesign; imported by nothing. `LeaderboardView` hand-rolled
  `.view-toggle` to do the same job.
- **Seven classless interactive elements** render as native browser widgets:
  Rename, Delete, Save and Cancel in `CollectionsView`; "Mark as experienced"
  in `LeaderboardView`; and the two export anchors at
  `LeaderboardView.vue:17-18`, which render as raw blue underlined links.
- **Four unstyled native `<select>` collection pickers** in Matchup,
  Leaderboard and Import; a fifth in `CollectionsView` is styled differently
  again.
- **Five separate button implementations** expressing the same intent:
  `.primary`, `.switch-user`, `.export-trigger`, `.not-experienced-toggle`,
  `.view-toggle button`.
- **Three hardcoded hex values** bypassing the token system:
  `MatchupCard.vue:60`, `NavRail.vue:175`, `NavRail.vue:211`.

**Root cause.** The design language exists only as prose in a spec document
and as per-component scoped CSS. There is no shared implementation of a
button, a field, or a card, so every new view re-invents them — and nothing
fails when one drifts. The orphaned `SegmentedControl` proves the point: a
correct, tested component sat unused for seven commits because nothing
pointed at it and nothing noticed.

## 3. Architecture

Two cooperating layers. The split matters because the drift has two distinct
shapes: *nobody styled this* (the classless elements) and *everybody styled
this differently* (the five button implementations). One layer addresses
each.

### 3.1 Base element layer

Appended to `frontend/src/styles/tokens.css`. Bare `button`, `input`,
`select`, `textarea` and `a` receive the design language directly, so a
classless element degrades to on-brand rather than to a native widget.

This does not fight the existing scoped styles. Vue compiles scoped CSS to
`.class[data-v-hash]` (specificity 0,2,0); the base layer uses bare element
selectors (0,0,1). Component styles always win. The base layer is a floor,
never an override.

**Risk.** Global element styles can still perturb the thirteen files that
already carry scoped styles, wherever one sets only some properties and
inherits the rest. Mitigated by keeping the base layer to safe defaults
(font, radius, cursor, colors — not layout or sizing) and by re-walking every
screen in a browser against the 2026-09-18 screenshots before merge. This is
the highest-risk part of the change and should be the first thing verified,
not the last.

### 3.2 `src/ui/` primitives

Anything with variants or behavior becomes a component. These are how views
are meant to be built; the base layer only catches what slips.

| Component | API | Replaces |
|---|---|---|
| `UiButton` | `variant`: primary \| secondary \| ghost \| danger · `size`: sm \| md | 5 duplicate button styles, 7 classless elements |
| `UiSelect` | `modelValue`, `options: [{ value, label }]` | 3 unstyled native selects |
| `UiInput` | `modelValue`, native attributes pass through | 12 ad-hoc inputs across Login, Import, Collections |
| `UiCard` | optional `title`, default slot | `.card`, defined twice (Collections, Import) |
| `SegmentedControl` | *(exists — relocated to `ui/` and finally used)* | `.view-toggle` in `LeaderboardView` |

`UiButton` renders a real `<button>` and passes through `type` and listeners,
so existing `@click.stop` behavior on `MatchupCard` is preserved exactly.
`UiSelect` wraps a native `<select>` rather than replacing it, keeping
keyboard accessibility and the native mobile picker.

### 3.3 Domain component

`components/CollectionPicker.vue` — wraps `UiSelect`, reads
`collections.items` and `collections.selectedId`, calls `collections.select()`,
and emits `change` so each view can reload its own data. This collapses three
hand-wired copies of the same markup and store logic into one.

It lives in `components/`, not `ui/`: it knows about the collections store,
so it is domain-aware, not a primitive. Keeping that boundary clean is what
lets the guardrail in §5 assert that everything in `ui/` is generic.

### 3.4 New tokens

Retiring the three hardcoded hex values requires naming what they are:

```css
--bg-poster-placeholder: #191d25;  /* MatchupCard poster fallback */
--bg-icon: #2c313c;                /* NavRail nav icons */
--bg-avatar: #3a4150;              /* NavRail session avatar */
```

## 4. Refactor Map

Presentation only. No behavior changes, no backend changes.

| File | Change |
|---|---|
| `styles/tokens.css` | Add base element layer + 3 tokens |
| `ui/UiButton.vue` | New |
| `ui/UiSelect.vue` | New |
| `ui/UiInput.vue` | New |
| `ui/UiCard.vue` | New |
| `ui/SegmentedControl.vue` | Moved from `components/` |
| `components/CollectionPicker.vue` | New |
| `views/LoginView.vue` | 2 inputs + submit → `UiInput`, `UiButton` |
| `views/MatchupView.vue` | select → `CollectionPicker`; skip → `UiButton` |
| `views/LeaderboardView.vue` | select → `CollectionPicker`; `.view-toggle` → `SegmentedControl`; export anchors and "Mark as experienced" → `UiButton` |
| `views/ImportView.vue` | 3 selects → `UiSelect`/`CollectionPicker`; manual-add fields → `UiInput`; `.card` → `UiCard` |
| `views/CollectionsView.vue` | Create form → `UiInput`/`UiSelect`/`UiButton`; Rename/Delete/Save/Cancel → `UiButton` |
| `components/NavRail.vue` | Buttons → `UiButton variant="ghost"`; 2 hex → tokens |
| `components/MatchupCard.vue` | Choose → `UiButton primary`; not-experienced → `UiButton danger`; 1 hex → token |

## 5. The Guardrail

`frontend/tests/design-system.spec.js` — plain Vitest reading source files
from disk. No new dependencies, and it runs in existing CI, which already
executes `npm run test`.

Three assertions:

1. **No hex literals in `.vue` files.** `tokens.css` is the only place a
   color is defined.
2. **No bare `<button>`, `<select>` or `<input>` under `src/views/`.** Views
   compose primitives. `src/ui/` is exempt, since primitives are what wrap
   the native elements.
3. **Every component in `src/ui/` is imported somewhere.** This is the check
   that would have caught `SegmentedControl` sitting unused for seven
   commits.

Each failure names the offending file and states the fix, so the message is
actionable without opening the test.

Assertion 2 is deliberately scoped to `src/views/` rather than all of `src/`.
Components legitimately need bare elements — the point is that *views*, where
new work lands, compose rather than re-implement.

## 6. Conventions

Written to `frontend/UI_CONVENTIONS.md`, next to the code it governs:

- Colors come from `tokens.css`. A new color means a new token with a
  semantic name.
- Views compose `ui/` primitives; they do not style native elements.
- A variant of an existing primitive is a prop, not a new component.
- A component that needs store access is a domain component in
  `components/`, not a primitive in `ui/`.
- Adding a view: use `UiCard` for panels, `CollectionPicker` if it is
  collection-scoped, and run `npm run test` before committing.

## 7. Testing

**All 40 frontend and 110 backend tests must pass unchanged.** If a refactor
step requires editing an existing test, that step has changed behavior and is
wrong. The existing specs that mount `MatchupCard`, `LeaderboardView` and
`CollectionsView` are the regression net for this work.

New:

- `UiButton.spec.js` — variant maps to class; click emits; `type` passes
  through.
- `UiSelect.spec.js` — `modelValue` selects the right option; change emits
  `update:modelValue`.
- `CollectionPicker.spec.js` — renders store collections, calls
  `collections.select()` with a Number, emits `change`.
- `design-system.spec.js` — the three guardrail assertions.

Visual verification: re-walk Login, Matchup, Leaderboard, Collections and
Import in a browser, comparing against the 2026-09-18 screenshots. Scoped CSS
is not unit-testable and this project has no visual-regression harness, so
this step is manual and required — consistent with the existing practice in
the wireframe spec (§8).

## 8. Out of Scope

- Backend of any kind, including the orphaned-`MediaItem` question in
  `docs/BACKLOG.md`.
- Elo, pairing and tier logic.
- Any view behavior change. This spec moves styling, not function.
- The P1/P2 repairs in `docs/BACKLOG.md` — they are tracked as tasks, and
  fixing them here would tangle behavior changes into a presentation
  refactor.
- A visual-regression harness. Worth considering once the primitive layer
  exists and there is a stable surface to snapshot; premature before that.
- Dark/light theming. The app is dark-only by design and nothing has asked
  for a second theme.
