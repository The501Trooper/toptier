# UI Conventions

The rules below are enforced by `tests/design-system.spec.js`. A violation
fails the build, so this document explains the reasoning rather than
serving as a checklist someone has to remember.

## Colors

Every color is a token in `src/styles/tokens.css`, referenced as
`var(--token)`. A new color means a new token with a semantic name
(`--bg-avatar`, not `--grey-4`). Hex literals in `.vue` files fail the build.

## Views compose, components implement

Views in `src/views/` build from the primitives in `src/ui/`. They do not
style native `<button>` or `<select>` elements — that duplication is what
produced five separate button implementations before this layer existed.

## The two layers

- **Base element layer** (`tokens.css`): styles bare elements so anything
  unstyled still looks like the app rather than a native browser widget.
  A floor, not an override — scoped component CSS always wins on specificity.
- **`src/ui/` primitives**: `UiButton`, `UiInput`, `UiSelect`, `UiCard`,
  `SegmentedControl`. Single-root components, so `class`, `type` and `value`
  fall through to the underlying element.

## Variants are props

A new visual treatment of an existing primitive is a prop value, not a new
component. `UiButton` carries `variant` (primary/secondary/ghost/danger/link)
and `size` (sm/md). Adding `variant="warning"` is right; adding
`UiWarningButton` is not. A view that finds itself reaching for `!important`
to fight a primitive's own styles is missing a variant, not a reason to
override — that fight is exactly what this rule exists to prevent.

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
