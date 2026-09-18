# UI Conventions

The rules below are enforced by `tests/design-system.spec.js`. A violation
fails the build, so this document explains the reasoning rather than
serving as a checklist someone has to remember.

## Colors

Every color is a token in `src/styles/tokens.css`, referenced as
`var(--token)`. A new color means a new token with a semantic name
(`--bg-avatar`, not `--grey-4`). Hex literals and `rgb()`/`rgba()`/`hsl()`/
`hsla()` literals in `.vue` files both fail the build — `tokens.css` is the
only place a raw color value is allowed to live.

## Views and components compose, primitives implement

Views in `src/views/` and domain components in `src/components/` build from
the primitives in `src/ui/`. They do not style native `<button>`, `<select>`,
`<input>` or `<textarea>` elements — that duplication is what produced five
separate button implementations before this layer existed. The one
documented exception is `views/ImportView.vue`, whose submit handlers read
fields directly off the form element by name and rely on native form
submission; converting those controls would change behavior, so the
guardrail exempts that file by name.

## The two layers

- **Base element layer** (`tokens.css`): styles bare elements so anything
  unstyled still looks like the app rather than a native browser widget.
  A floor, not an override — scoped component CSS always wins on specificity.
- **`src/ui/` primitives**: `UiButton`, `UiInput`, `UiSelect`, `UiCard`,
  `SegmentedControl`. Single-root components, so `class`, `type` and `value`
  fall through to the underlying element.

## Variants are props

A new visual treatment of an existing primitive is a prop value, not a new
component. `UiButton` carries `variant`
(primary/secondary/ghost/danger/outline/plain) and `size` (sm/md). Adding
`variant="warning"` is right; adding `UiWarningButton` is not. A view that
finds itself reaching for `!important` to fight a primitive's own styles is
missing a variant, not a reason to override — that fight is exactly what
this rule exists to prevent.

`variant="plain"` is the chromeless text control (was `variant="link"`
before `UiButton` grew an `href` prop, when a variant also named "link" got
confusing next to an anchor). It intentionally ignores `size` — it always
renders at a fixed 12.5px with no padding, since it's meant to read as
inline text rather than a sized control. Pairing it with `size="sm"` has no
visible effect.

`UiButton` also takes an optional `href`. When set, it renders an `<a>`
instead of a `<button>`, carrying the same variant/size classes — this is
what lets a download link (e.g. `LeaderboardView`'s export links, which need
a real anchor with `download`) share the same primitive as a real button.
It does not do Vue Router navigation; a view that needs client-side routing
keeps using `router-link` instead (see `MatchupView`'s exit link).

## Primitives are generic

A component that reads a store is a domain component in `src/components/`,
not a primitive in `src/ui/`. `CollectionPicker` wraps `UiSelect` and knows
about the collections store, which is exactly why it does not live in `ui/`.

## Unused primitives fail the build

`SegmentedControl` was built, styled, tested, and then sat unused for seven
commits while `LeaderboardView` hand-rolled the same control. The guardrail
now catches that. Adopt a primitive or delete it.

## Adding a view

1. `UiCard` for panels.
2. `CollectionPicker` if the view is collection-scoped.
3. `UiButton`/`UiInput`/`UiSelect` for controls.
4. `npm run test` before committing.
