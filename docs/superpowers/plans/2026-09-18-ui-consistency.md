# UI Consistency Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the drifted, per-view CSS in the MediaRanker frontend with a shared UI primitive layer, and add an automated guardrail so future drift fails the build.

**Architecture:** Two cooperating layers. A base element layer in `tokens.css` styles bare `button`/`input`/`select`/`a` so classless elements degrade to on-brand instead of native. A `src/ui/` primitive layer (`UiButton`, `UiSelect`, `UiInput`, `UiCard`, plus the orphaned `SegmentedControl`) handles anything with variants. Vue scoped CSS compiles to specificity (0,2,0) and always beats the base layer's (0,0,1), so component styles win and the base layer acts only as a floor.

**Tech Stack:** Vue 3 (`<script setup>`), Vite, Vitest + `@vue/test-utils`, Pinia. Plain CSS custom properties — no CSS framework, no new dependencies.

**Spec:** `docs/superpowers/specs/2026-09-18-ui-consistency-design.md`

## Global Constraints

- **No new dependencies.** Plain CSS and Vue SFCs only.
- **All 40 existing frontend tests and 110 backend tests must pass unchanged.** If a step requires editing an existing test, that step has changed behavior and is wrong — stop and re-read the task.
- **No backend files change.** Nothing under `backend/` is touched.
- **No view behavior changes.** This plan moves styling, not function.
- **Every primitive is single-root**, so Vue's attribute fallthrough forwards `class`, `type` and `value` onto the rendered native element. Several existing tests depend on this — see the Fallthrough Contract below.
- Colors live only in `frontend/src/styles/tokens.css`. Everywhere else uses `var(--token)`.
- Run tests from `frontend/`: `npm run test`.

## Fallthrough Contract (read before Task 2)

Existing tests query the DOM by class and attribute. The primitives must let these keep matching without test edits:

| Existing assertion | File | What it requires |
|---|---|---|
| `.choose-button`, `.not-experienced-button` | `MatchupCard.spec.js` | `UiButton` forwards `class` to its `<button>` |
| `.not-experienced-toggle` | `LeaderboardView.spec.js:61,70,74` | same |
| `.view-toggle button[value="list"]` | `LeaderboardView.spec.js:71` | `SegmentedControl` renders `value` on each button **and** accepts a `view-toggle` class on its root |
| `wrapper.find('select')` | `LeaderboardView.spec.js:91` | `UiSelect` renders a real `<select>` |
| `input[type="text"]` | `CollectionsView.spec.js` | `UiInput` forwards `type` |
| buttons found by text `Save`/`Rename`/`Delete` | `CollectionsView.spec.js` | `UiButton` renders its slot as the button's text |

A Vue 3 `<script setup>` component with one root element forwards unrecognized attributes automatically. Do not add `inheritAttrs: false` to any primitive.

---

### Task 1: Base element layer and missing tokens

Highest-risk task, done first so any visual regression surfaces before the refactor is built on top of it.

**Files:**
- Modify: `frontend/src/styles/tokens.css`

**Interfaces:**
- Consumes: nothing.
- Produces: tokens `--bg-poster-placeholder`, `--bg-icon`, `--bg-avatar`; base styling for bare `button`, `input`, `select`, `textarea`, `a`.

- [ ] **Step 1: Add the three missing tokens**

In `frontend/src/styles/tokens.css`, inside the `:root` block, after the `--tag-*` group:

```css
  /* component surfaces (were hardcoded before the primitive layer) */
  --bg-poster-placeholder: #191d25;
  --bg-icon: #2c313c;
  --bg-avatar: #3a4150;
```

- [ ] **Step 2: Replace the existing element reset with the base layer**

Replace this block at the end of `tokens.css`:

```css
button,
input,
select {
  font-family: inherit;
}
```

with:

```css
/* Base element layer.
   A floor, not an override: scoped component CSS compiles to (0,2,0) and
   always wins over these (0,0,1) element selectors. Its job is to keep a
   classless element on-brand instead of rendering as a native widget.
   Deliberately limited to font, color, border, radius and cursor — no
   layout or sizing, which would perturb already-styled components. */

button {
  font-family: inherit;
  font-size: 13px;
  color: var(--text-primary);
  background: var(--bg-raised);
  border: 1px solid var(--border-button);
  border-radius: var(--radius-chip);
  padding: 7px 12px;
  cursor: pointer;
}

button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

input,
select,
textarea {
  font-family: inherit;
  font-size: 13px;
  color: var(--text-primary);
  background: var(--bg-input);
  border: 1px solid var(--border-button);
  border-radius: var(--radius-chip);
  padding: 8px 10px;
}

input:focus-visible,
select:focus-visible,
textarea:focus-visible,
button:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}

a {
  color: var(--accent-text);
}
```

- [ ] **Step 3: Run the full suite**

Run: `npm run test`
Expected: PASS, 40 tests. This changes no markup, so nothing should move.

- [ ] **Step 4: Verify in the browser**

```bash
cd ../ && docker compose up -d --build frontend
```

Open `http://localhost:8080` and walk Login, Matchup, Leaderboard, Collections, Import.

Expected improvements: the Rename/Delete/Save/Cancel buttons in Collections, "Mark as experienced" in Leaderboard, and the collection dropdowns now inherit the dark palette instead of rendering as native widgets.

Expected *non*-changes: `MatchupCard`'s Choose button, `NavRail`'s nav items, the tier badges and the Login card must look exactly as before. If any of them shifted, a component was relying on a browser default — fix it by adding the property explicitly to that component's own scoped CSS, not by weakening the base layer.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/styles/tokens.css
git commit -m "feat(ui): add base element layer and component surface tokens"
```

---

### Task 2: UiButton

**Files:**
- Create: `frontend/src/ui/UiButton.vue`
- Test: `frontend/tests/UiButton.spec.js`

**Interfaces:**
- Consumes: tokens from Task 1.
- Produces: `UiButton` with props `variant: 'primary' | 'secondary' | 'ghost' | 'danger'` (default `'secondary'`) and `size: 'sm' | 'md'` (default `'md'`). Renders a single `<button>` with class `ui-button`, `variant-<variant>`, `size-<size>`, plus any fallthrough class. Default slot becomes the button text. Used by Tasks 5-9.

- [ ] **Step 1: Write the failing test**

Create `frontend/tests/UiButton.spec.js`:

```javascript
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import UiButton from '../src/ui/UiButton.vue'

describe('UiButton', () => {
  it('renders its slot as the button text', () => {
    const wrapper = mount(UiButton, { slots: { default: 'Save' } })
    expect(wrapper.element.tagName).toBe('BUTTON')
    expect(wrapper.text()).toBe('Save')
  })

  it('applies the variant and size classes', () => {
    const wrapper = mount(UiButton, { props: { variant: 'danger', size: 'sm' } })
    expect(wrapper.classes()).toContain('variant-danger')
    expect(wrapper.classes()).toContain('size-sm')
  })

  it('defaults to the secondary variant at medium size', () => {
    const wrapper = mount(UiButton)
    expect(wrapper.classes()).toContain('variant-secondary')
    expect(wrapper.classes()).toContain('size-md')
  })

  it('forwards a class from the parent so existing selectors keep matching', () => {
    const wrapper = mount(UiButton, { attrs: { class: 'choose-button' } })
    expect(wrapper.classes()).toContain('choose-button')
    expect(wrapper.classes()).toContain('ui-button')
  })

  it('forwards type and emits click', async () => {
    const wrapper = mount(UiButton, { attrs: { type: 'submit' } })
    expect(wrapper.attributes('type')).toBe('submit')
    await wrapper.trigger('click')
    expect(wrapper.emitted('click')).toHaveLength(1)
  })
})
```

- [ ] **Step 2: Run it to verify it fails**

Run: `npm run test -- UiButton`
Expected: FAIL — cannot resolve `../src/ui/UiButton.vue`.

- [ ] **Step 3: Write the implementation**

Create `frontend/src/ui/UiButton.vue`:

```vue
<script setup>
defineProps({
  variant: {
    type: String,
    default: 'secondary',
    validator: (v) => ['primary', 'secondary', 'ghost', 'danger'].includes(v),
  },
  size: {
    type: String,
    default: 'md',
    validator: (v) => ['sm', 'md'].includes(v),
  },
})
</script>

<template>
  <button type="button" class="ui-button" :class="[`variant-${variant}`, `size-${size}`]">
    <slot />
  </button>
</template>

<style scoped>
.ui-button {
  font-family: var(--font-body);
  border-radius: 9px;
  border: 1px solid transparent;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.size-md {
  font-size: 12.5px;
  padding: 8px 14px;
}

.size-sm {
  font-size: 11.5px;
  padding: 5px 9px;
}

.variant-primary {
  background: var(--accent);
  color: var(--text-on-accent);
  font-weight: 600;
}

.variant-secondary {
  background: var(--bg-raised);
  border-color: var(--border-button);
  color: var(--text-primary);
}

.variant-ghost {
  background: transparent;
  border-color: var(--border-button);
  color: var(--text-muted);
}

.variant-danger {
  background: var(--danger-tint);
  border-color: var(--danger);
  color: var(--danger-text);
}

.ui-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>
```

Note: `type="button"` is a default that a fallthrough `type="submit"` overrides, because fallthrough attributes are applied after the template's own.

- [ ] **Step 4: Run the tests**

Run: `npm run test -- UiButton`
Expected: PASS, 5 tests.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/ui/UiButton.vue frontend/tests/UiButton.spec.js
git commit -m "feat(ui): add UiButton primitive"
```

---

### Task 3: UiInput and UiSelect

**Files:**
- Create: `frontend/src/ui/UiInput.vue`
- Create: `frontend/src/ui/UiSelect.vue`
- Test: `frontend/tests/UiInput.spec.js`
- Test: `frontend/tests/UiSelect.spec.js`

**Interfaces:**
- Consumes: tokens from Task 1.
- Produces:
  - `UiInput` — prop `modelValue: String`, emits `update:modelValue`. Renders a single `<input class="ui-input">`; `type` and other attributes fall through.
  - `UiSelect` — props `modelValue: [String, Number]`, `options: Array<{ value, label }>`, emits `update:modelValue` with the raw option value. Renders a single `<select class="ui-select">` with one `<option>` per entry.

- [ ] **Step 1: Write the failing tests**

Create `frontend/tests/UiInput.spec.js`:

```javascript
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import UiInput from '../src/ui/UiInput.vue'

describe('UiInput', () => {
  it('renders an input carrying modelValue', () => {
    const wrapper = mount(UiInput, { props: { modelValue: 'Dune' } })
    expect(wrapper.element.tagName).toBe('INPUT')
    expect(wrapper.element.value).toBe('Dune')
  })

  it('emits update:modelValue on input', async () => {
    const wrapper = mount(UiInput, { props: { modelValue: '' } })
    await wrapper.setValue('Arrakis')
    expect(wrapper.emitted('update:modelValue')).toEqual([['Arrakis']])
  })

  it('forwards type so input[type="text"] selectors keep matching', () => {
    const wrapper = mount(UiInput, { props: { modelValue: '' }, attrs: { type: 'text' } })
    expect(wrapper.attributes('type')).toBe('text')
  })
})
```

Create `frontend/tests/UiSelect.spec.js`:

```javascript
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import UiSelect from '../src/ui/UiSelect.vue'

const options = [
  { value: 1, label: 'Movies' },
  { value: 2, label: 'Games' },
]

describe('UiSelect', () => {
  it('renders a native select with one option per entry', () => {
    const wrapper = mount(UiSelect, { props: { modelValue: 1, options } })
    expect(wrapper.element.tagName).toBe('SELECT')
    const rendered = wrapper.findAll('option')
    expect(rendered).toHaveLength(2)
    expect(rendered[0].text()).toBe('Movies')
  })

  it('marks the option matching modelValue as selected', () => {
    const wrapper = mount(UiSelect, { props: { modelValue: 2, options } })
    expect(wrapper.element.value).toBe('2')
  })

  it('emits update:modelValue with the selected option value', async () => {
    const wrapper = mount(UiSelect, { props: { modelValue: 1, options } })
    await wrapper.setValue('2')
    expect(wrapper.emitted('update:modelValue')).toEqual([[2]])
  })
})
```

The last assertion matters: the DOM always hands back a string, but consumers select collections by numeric id. `UiSelect` maps the raw DOM value back to the original option's value so `collections.select()` keeps receiving a Number.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm run test -- UiInput UiSelect`
Expected: FAIL — cannot resolve either module.

- [ ] **Step 3: Write the implementations**

Create `frontend/src/ui/UiInput.vue`:

```vue
<script setup>
defineProps({
  modelValue: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue'])
</script>

<template>
  <input
    class="ui-input"
    :value="modelValue"
    @input="emit('update:modelValue', $event.target.value)"
  />
</template>

<style scoped>
.ui-input {
  background: var(--bg-input);
  border: 1px solid var(--border-button);
  color: var(--text-primary);
  border-radius: var(--radius-chip);
  padding: 8px 10px;
  font-size: 13px;
  font-family: var(--font-body);
}

.ui-input::placeholder {
  color: var(--text-faint);
}
</style>
```

Create `frontend/src/ui/UiSelect.vue`:

```vue
<script setup>
const props = defineProps({
  modelValue: { type: [String, Number], default: '' },
  options: { type: Array, required: true },
})

const emit = defineEmits(['update:modelValue'])

function onChange(event) {
  // The DOM hands back a string; map it to the option's original value so
  // numeric ids stay numeric for consumers like the collections store.
  const match = props.options.find((o) => String(o.value) === event.target.value)
  emit('update:modelValue', match ? match.value : event.target.value)
}
</script>

<template>
  <select class="ui-select" :value="modelValue" @change="onChange">
    <option v-for="option in options" :key="option.value" :value="option.value">
      {{ option.label }}
    </option>
  </select>
</template>

<style scoped>
.ui-select {
  background: var(--bg-input);
  border: 1px solid var(--border-button);
  color: var(--text-primary);
  border-radius: var(--radius-chip);
  padding: 8px 10px;
  font-size: 13px;
  font-family: var(--font-body);
  cursor: pointer;
}
</style>
```

- [ ] **Step 4: Run the tests**

Run: `npm run test -- UiInput UiSelect`
Expected: PASS, 6 tests.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/ui/UiInput.vue frontend/src/ui/UiSelect.vue frontend/tests/UiInput.spec.js frontend/tests/UiSelect.spec.js
git commit -m "feat(ui): add UiInput and UiSelect primitives"
```

---

### Task 4: UiCard, and relocating SegmentedControl

`UiCard` is trivial enough that it does not warrant its own test beyond the views that consume it; the `SegmentedControl` move is what carries this task's risk.

**Files:**
- Create: `frontend/src/ui/UiCard.vue`
- Move: `frontend/src/components/SegmentedControl.vue` → `frontend/src/ui/SegmentedControl.vue`
- Modify: `frontend/src/ui/SegmentedControl.vue` (add `value` attribute)
- Modify: `frontend/tests/SegmentedControl.spec.js:4` (import path only)

**Interfaces:**
- Consumes: tokens from Task 1.
- Produces: `UiCard` with optional `title: String` and a default slot. `SegmentedControl` at its new path, now rendering `:value="option.value"` on each button.

**Note on the one permitted test edit:** `SegmentedControl.spec.js` changes its *import path* only — no assertion changes. This is a file move, not a behavior change, and is the single exception to the "no test edits" constraint.

- [ ] **Step 1: Create UiCard**

Create `frontend/src/ui/UiCard.vue`:

```vue
<script setup>
defineProps({
  title: { type: String, default: '' },
})
</script>

<template>
  <section class="ui-card">
    <h3 v-if="title" class="ui-card-title">{{ title }}</h3>
    <slot />
  </section>
</template>

<style scoped>
.ui-card {
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card);
  padding: 18px;
}

.ui-card-title {
  font-family: var(--font-display);
  font-size: 14px;
  margin: 0 0 12px;
}
</style>
```

- [ ] **Step 2: Move SegmentedControl and add the value attribute**

```bash
git mv frontend/src/components/SegmentedControl.vue frontend/src/ui/SegmentedControl.vue
```

In `frontend/src/ui/SegmentedControl.vue`, add `:value="option.value"` to the button:

```vue
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      :value="option.value"
      :class="{ active: option.value === modelValue }"
      @click="emit('update:modelValue', option.value)"
    >
      {{ option.label }}
    </button>
```

This is what lets `LeaderboardView.spec.js:71`'s `button[value="list"]` selector keep matching after Task 6 swaps the hand-rolled toggle out.

- [ ] **Step 3: Update the test's import path**

In `frontend/tests/SegmentedControl.spec.js`, line 4:

```javascript
import SegmentedControl from '../src/ui/SegmentedControl.vue'
```

- [ ] **Step 4: Run the full suite**

Run: `npm run test`
Expected: PASS, 51 tests (40 original + 11 new from Tasks 2-3).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/ui/ frontend/tests/SegmentedControl.spec.js
git commit -m "feat(ui): add UiCard and relocate SegmentedControl into ui/"
```

---

### Task 5: CollectionPicker

**Files:**
- Create: `frontend/src/components/CollectionPicker.vue`
- Test: `frontend/tests/CollectionPicker.spec.js`

**Interfaces:**
- Consumes: `UiSelect` (Task 3); `useCollectionsStore` from `src/stores/collections.js`, which exposes `items`, `selectedId`, and `select(id)`.
- Produces: `CollectionPicker`, emitting `change` after the store selection updates. Consumed by Tasks 6 and 7.

It lives in `components/`, not `ui/`, because it reads a store — the guardrail in Task 9 asserts `ui/` stays generic.

- [ ] **Step 1: Write the failing test**

Create `frontend/tests/CollectionPicker.spec.js`:

```javascript
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import CollectionPicker from '../src/components/CollectionPicker.vue'
import { useCollectionsStore } from '../src/stores/collections'

describe('CollectionPicker', () => {
  let store

  beforeEach(() => {
    setActivePinia(createPinia())
    store = useCollectionsStore()
    store.items = [
      { id: 1, name: 'Movies', media_type: 'movie', item_count: 3 },
      { id: 2, name: 'Games', media_type: 'game', item_count: 1 },
    ]
    store.selectedId = 1
  })

  it('renders one option per collection in the store', () => {
    const wrapper = mount(CollectionPicker)
    const options = wrapper.findAll('option')
    expect(options).toHaveLength(2)
    expect(options[0].text()).toBe('Movies')
    expect(options[1].text()).toBe('Games')
  })

  it('selecting a collection updates the store with a Number and emits change', async () => {
    const wrapper = mount(CollectionPicker)
    await wrapper.find('select').setValue('2')
    expect(store.selectedId).toBe(2)
    expect(wrapper.emitted('change')).toHaveLength(1)
  })

  it('can show the media type alongside the name', () => {
    const wrapper = mount(CollectionPicker, { props: { showMediaType: true } })
    expect(wrapper.findAll('option')[0].text()).toBe('Movies (movie)')
  })
})
```

The third case exists because `ImportView` labels its picker `Name (media_type)` while Matchup and Leaderboard show the name alone — one component, one prop, rather than two components.

- [ ] **Step 2: Run it to verify it fails**

Run: `npm run test -- CollectionPicker`
Expected: FAIL — cannot resolve `../src/components/CollectionPicker.vue`.

- [ ] **Step 3: Write the implementation**

Create `frontend/src/components/CollectionPicker.vue`:

```vue
<script setup>
import { computed } from 'vue'

import { useCollectionsStore } from '../stores/collections'
import UiSelect from '../ui/UiSelect.vue'

const props = defineProps({
  showMediaType: { type: Boolean, default: false },
})

const emit = defineEmits(['change'])

const collections = useCollectionsStore()

const options = computed(() =>
  collections.items.map((c) => ({
    value: c.id,
    label: props.showMediaType ? `${c.name} (${c.media_type})` : c.name,
  })),
)

function onSelect(id) {
  collections.select(id)
  emit('change')
}
</script>

<template>
  <UiSelect :model-value="collections.selectedId" :options="options" @update:model-value="onSelect" />
</template>
```

`collections.select()` already coerces to Number, so no conversion is needed here.

- [ ] **Step 4: Run the tests**

Run: `npm run test -- CollectionPicker`
Expected: PASS, 3 tests.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/CollectionPicker.vue frontend/tests/CollectionPicker.spec.js
git commit -m "feat(ui): add CollectionPicker domain component"
```

---

### Task 6: Refactor LeaderboardView

The riskiest refactor, because three existing assertions target this file's markup. Doing it early means the fallthrough contract is proven before the remaining views depend on it.

**Files:**
- Modify: `frontend/src/views/LeaderboardView.vue`

**Interfaces:**
- Consumes: `UiButton` (Task 2), `SegmentedControl` (Task 4), `CollectionPicker` (Task 5).
- Produces: nothing new.

- [ ] **Step 1: Replace the imports and add the view state binding**

In the `<script setup>` block, add to the existing imports:

```javascript
import CollectionPicker from '../components/CollectionPicker.vue'
import SegmentedControl from '../ui/SegmentedControl.vue'
import UiButton from '../ui/UiButton.vue'
```

Add below the existing `view` ref:

```javascript
const VIEW_OPTIONS = [
  { value: 'tiers', label: 'Tiers' },
  { value: 'list', label: 'List' },
]
```

- [ ] **Step 2: Replace the header markup**

Replace the `<select>` (line ~61) with:

```vue
      <CollectionPicker @change="load" />
```

Replace the entire `.view-toggle` `<div>` block with:

```vue
      <SegmentedControl v-model="view" :options="VIEW_OPTIONS" class="view-toggle" />
```

The `view-toggle` class lands on `SegmentedControl`'s root via fallthrough, and Task 4 added `value` to its buttons — together these keep `.view-toggle button[value="list"]` matching.

Replace the two bare export anchors (lines ~17-18). These stay anchors rather than becoming `UiButton`: a download needs a real `<a href download>`, and `UiButton` renders a `<button>`. Give them the shared button styling instead:

```vue
      <a class="export-link" :href="exportUrl('markdown')" download>Export Markdown</a>
      <a class="export-link" :href="exportUrl('json')" download>Export JSON</a>
```

and add to this view's scoped style block:

```css
.export-link {
  background: transparent;
  border: 1px solid var(--border-button);
  color: var(--text-muted);
  border-radius: 9px;
  padding: 7px 12px;
  font-size: 12.5px;
  text-decoration: none;
}
```

- [ ] **Step 3: Replace the remaining bare elements**

Replace the "Mark as experienced" button (line ~48) with:

```vue
          <UiButton variant="ghost" size="sm" @click="markExperienced(entry.id)">Mark as experienced</UiButton>
```

Replace the `.not-experienced-toggle` button with:

```vue
      <UiButton variant="ghost" class="not-experienced-toggle" @click="notExperiencedExpanded = !notExperiencedExpanded">
        {{ notExperiencedExpanded ? 'Hide' : `Show ${notExperienced.length}` }} not interacted with ▾
      </UiButton>
```

Keep the existing text logic exactly as the file currently has it — do not reword the label, because `LeaderboardView.spec.js` may match on it. Read the current template first and preserve its expression verbatim.

- [ ] **Step 4: Delete the now-dead CSS**

From this view's `<style scoped>`, delete the `.view-toggle`, `.view-toggle button`, `.view-toggle button.active` and `.not-experienced-toggle` rules. Keep `.view-toggle` out entirely — `SegmentedControl` owns that styling now.

- [ ] **Step 5: Run the full suite**

Run: `npm run test`
Expected: PASS, 54 tests. `LeaderboardView.spec.js`'s five tests are the real gate — if `.view-toggle button[value="list"]` or `.not-experienced-toggle` fails to match, the fallthrough contract is broken; fix the component, not the test.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/views/LeaderboardView.vue
git commit -m "refactor(ui): move LeaderboardView onto shared primitives"
```

---

### Task 7: Refactor CollectionsView, ImportView, MatchupView and LoginView

**Files:**
- Modify: `frontend/src/views/CollectionsView.vue`
- Modify: `frontend/src/views/ImportView.vue`
- Modify: `frontend/src/views/MatchupView.vue`
- Modify: `frontend/src/views/LoginView.vue`

**Interfaces:**
- Consumes: `UiButton`, `UiInput`, `UiSelect`, `UiCard`, `CollectionPicker`.
- Produces: nothing new.

- [ ] **Step 1: CollectionsView**

Import the primitives:

```javascript
import UiButton from '../ui/UiButton.vue'
import UiCard from '../ui/UiCard.vue'
import UiInput from '../ui/UiInput.vue'
import UiSelect from '../ui/UiSelect.vue'
```

Add the media-type options next to the existing refs:

```javascript
const MEDIA_TYPES = [
  { value: 'movie', label: 'Movie' },
  { value: 'tv', label: 'TV' },
  { value: 'game', label: 'Game' },
  { value: 'book', label: 'Book' },
]
```

In the template: replace both `<section class="card">` wrappers with `<UiCard title="Create a collection">` and `<UiCard title="Your collections">`, dropping the now-redundant `<h3>` elements. Replace the name input with `<UiInput v-model="newName" type="text" placeholder="Name (e.g. All Plex Movies)" required />`, the media-type select with `<UiSelect v-model="newMediaType" :options="MEDIA_TYPES" />`, and `<button type="submit" class="primary">Create</button>` with `<UiButton type="submit" variant="primary">Create</UiButton>`.

Replace the four bare buttons, preserving their text exactly — `CollectionsView.spec.js` finds them by text:

```vue
            <UiButton size="sm" @click="confirmRename">Save</UiButton>
            <UiButton size="sm" variant="ghost" @click="renamingId = null">Cancel</UiButton>
```

```vue
            <UiButton size="sm" @click="startRename(collection)">Rename</UiButton>
            <UiButton size="sm" variant="danger" @click="removeCollection(collection.id)">Delete</UiButton>
```

Replace the rename input with `<UiInput v-model="renameValue" type="text" @keyup.enter="confirmRename" />`.

From the scoped style block, delete the `.card`, `.card h3`, `input, select` and `.primary` rules — the primitives own those now. Keep `.collections-view`, `header h2`, `.subcopy`, `.collection-list`, `.collection-row`, `.collection-name`, `.collection-meta` and `.error`, which `CollectionsView.spec.js` queries.

- [ ] **Step 2: Run the suite after CollectionsView**

Run: `npm run test`
Expected: PASS, 54 tests. All four `CollectionsView.spec.js` tests must still pass — they query `.collection-row`, `input[type="text"]`, `form`, and buttons by text.

- [ ] **Step 3: ImportView**

Import `UiButton`, `UiCard`, `UiInput`, `UiSelect` and `CollectionPicker`. Add the media-type option arrays:

```javascript
const MEDIA_TYPES = [
  { value: 'movie', label: 'Movie' },
  { value: 'tv', label: 'TV' },
  { value: 'game', label: 'Game' },
  { value: 'book', label: 'Book' },
]

const DEFAULT_MEDIA_TYPES = [
  { value: '', label: 'No default (TXT lines must include a type)' },
  ...MEDIA_TYPES,
]
```

Replace the target-collection `<select>` with `<CollectionPicker show-media-type />`, every `<section class="card">` with `<UiCard>`, the manual-add text inputs with `<UiInput>`, and the connector/import/disconnect buttons with `<UiButton>` (`variant="primary"` for "Import selected" and "Add", `variant="ghost"` for "Disconnect" and "Connect").

Leave `<input type="file">` and the two `<select name="...">` elements inside the upload and manual-add forms as native elements **only if** the submit handlers read them via `form.file.files` / `form.media_type.value` — `ImportView`'s `uploadFile` and `addManually` do exactly that. Converting those to v-model primitives would change behavior, which this plan forbids. Add `class="ui-select"`-equivalent styling by leaving them bare: Task 1's base layer already styles them.

- [ ] **Step 4: MatchupView**

Import `CollectionPicker` and `UiButton`. Replace the `<select>` with `<CollectionPicker @change="matchup.loadMatchup()" />` and the skip button with `<UiButton variant="ghost" class="skip-button" @click="skip">↻ Skip matchup</UiButton>`. Delete the `.skip-button` background/border/color/padding declarations from the scoped style, keeping any layout-related ones.

Remove the now-unused `setCollection` function, since `CollectionPicker` owns selection.

- [ ] **Step 5: LoginView**

Import `UiButton` and `UiInput`. Replace the two `<input>` elements with `<UiInput v-model="username" type="text" ... />` and `<UiInput v-model="password" type="password" ... />`, preserving every existing attribute. Replace the submit button with `<UiButton type="submit" variant="primary">`. Delete the corresponding `input` and button rules from the scoped style, keeping the card layout rules.

- [ ] **Step 6: Run the full suite**

Run: `npm run test`
Expected: PASS, 54 tests.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/views/
git commit -m "refactor(ui): move remaining views onto shared primitives"
```

---

### Task 8: Refactor NavRail and MatchupCard, removing the last hardcoded colors

**Files:**
- Modify: `frontend/src/components/NavRail.vue`
- Modify: `frontend/src/components/MatchupCard.vue`

**Interfaces:**
- Consumes: `UiButton` (Task 2), tokens from Task 1.
- Produces: nothing new. After this task no `.vue` file contains a hex literal — the precondition for Task 9's guardrail.

- [ ] **Step 1: NavRail — replace hardcoded colors**

`frontend/src/components/NavRail.vue:175`: `background: #2c313c;` → `background: var(--bg-icon);`
`frontend/src/components/NavRail.vue:211`: `background: #3a4150;` → `background: var(--bg-avatar);`

Line numbers shifted when the export fix landed in commit `e083f6c` — locate them by the `.nav-icon` and `.avatar` rules rather than by line number.

- [ ] **Step 2: NavRail — adopt UiButton**

Import `UiButton`. Replace the `.switch-user` button with `<UiButton variant="ghost" size="sm" class="switch-user" @click="handleLogout">Switch user</UiButton>` and the `.export-trigger` button with `<UiButton variant="ghost" class="export-trigger" @click="exportOpen = !exportOpen">Export ▾</UiButton>`.

Leave the anchors and the copy button inside `.export-dropdown` as they are: they are already styled by the `.export-dropdown a, .export-dropdown button` descendant rule, and that rule is what gives the dropdown its flat list appearance. Wrapping them in `UiButton` would make each a bordered pill and visibly change the menu.

From the scoped style, delete the `.switch-user` and `.export-trigger` declarations that `UiButton` now provides (background, border, color, border-radius, padding, font-size, cursor). Keep `.export-trigger { width: 100%; }`, which is layout.

- [ ] **Step 3: MatchupCard — replace the hardcoded color and adopt UiButton**

Replace `background: #191d25;` in the `.poster-placeholder` rule with `background: var(--bg-poster-placeholder);`.

Replace the Choose button with:

```vue
        <UiButton
          variant="primary"
          class="choose-button"
          :class="{ filled: selected }"
          @click.stop="emit('pick', item.id)"
        >
          Choose
        </UiButton>
```

Replace the not-experienced button with:

```vue
        <UiButton
          variant="danger"
          size="sm"
          class="not-experienced-button"
          title="Haven't watched/read/played this"
          aria-label="Haven't watched/read/played this"
          @click.stop="emit('not-experienced', item.id)"
        >
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="9" />
            <line x1="5.5" y1="18.5" x2="18.5" y2="5.5" />
          </svg>
        </UiButton>
```

Both keep their original classes, which `MatchupCard.spec.js` queries, and both keep `@click.stop`, which the card's click-isolation tests depend on.

- [ ] **Step 4: Run the full suite**

Run: `npm run test`
Expected: PASS, 54 tests. All five `MatchupCard.spec.js` tests must pass — particularly the two asserting that clicking one button does not emit the other's event.

- [ ] **Step 5: Verify no hex literals remain**

Run: `grep -rn "#[0-9a-fA-F]\{3,8\}\b" frontend/src --include=*.vue`
Expected: no output.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/
git commit -m "refactor(ui): move NavRail and MatchupCard onto primitives and tokens"
```

---

### Task 9: The guardrail

**Files:**
- Create: `frontend/tests/design-system.spec.js`

**Interfaces:**
- Consumes: the file layout established by Tasks 1-8.
- Produces: three assertions that fail the build on drift. Runs in existing CI, which already executes `npm run test` — no workflow change.

- [ ] **Step 1: Write the guardrail test**

Create `frontend/tests/design-system.spec.js`:

```javascript
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'

import { describe, expect, it } from 'vitest'

const SRC = new URL('../src', import.meta.url).pathname

function walk(dir, predicate) {
  return readdirSync(dir).flatMap((entry) => {
    const full = join(dir, entry)
    if (statSync(full).isDirectory()) return walk(full, predicate)
    return predicate(full) ? [full] : []
  })
}

const vueFiles = walk(SRC, (f) => f.endsWith('.vue'))
const rel = (f) => f.slice(SRC.length + 1).replace(/\\/g, '/')

describe('design system', () => {
  it('defines colors only in tokens.css', () => {
    const offenders = vueFiles
      .filter((file) => /#[0-9a-fA-F]{3,8}\b/.test(readFileSync(file, 'utf8')))
      .map(rel)

    expect(
      offenders,
      `Hardcoded colors found in ${offenders.join(', ')}. ` +
        'Add a semantic token to src/styles/tokens.css and reference it with var().',
    ).toEqual([])
  })

  it('builds views from ui/ primitives rather than bare elements', () => {
    const offenders = vueFiles
      .filter((file) => rel(file).startsWith('views/'))
      .filter((file) => {
        const template = readFileSync(file, 'utf8').split('<style')[0]
        return /<(button|select)[\s>]/.test(template)
      })
      .map(rel)

    expect(
      offenders,
      `Bare <button> or <select> found in ${offenders.join(', ')}. ` +
        'Views compose UiButton/UiSelect from src/ui/ instead of styling native elements.',
    ).toEqual([])
  })

  it('imports every ui/ primitive somewhere', () => {
    const primitives = readdirSync(join(SRC, 'ui')).filter((f) => f.endsWith('.vue'))
    const allSource = vueFiles.map((f) => readFileSync(f, 'utf8')).join('\n')

    const orphans = primitives.filter((name) => !allSource.includes(`ui/${name}`))

    expect(
      orphans,
      `Unused components in src/ui/: ${orphans.join(', ')}. ` +
        'Adopt them or delete them — SegmentedControl sat unused for seven commits this way.',
    ).toEqual([])
  })
})
```

- [ ] **Step 2: Run it**

Run: `npm run test -- design-system`
Expected: PASS, 3 tests. If assertion 2 fails on `ImportView`, that is the deliberate exception from Task 7 Step 3 — the file input and the two `name=`-addressed selects that the submit handlers read directly. Resolve it by narrowing the regex to exclude `<select name=`, and add a comment in the test saying why, rather than converting those elements and changing behavior.

- [ ] **Step 3: Verify the guardrail actually catches drift**

Temporarily add `color: #ff0000;` to any `.vue` file's style block.

Run: `npm run test -- design-system`
Expected: FAIL on the first assertion, naming that file.

Revert the change and re-run to confirm PASS. A guardrail that has never been seen to fail is not known to work.

- [ ] **Step 4: Commit**

```bash
git add frontend/tests/design-system.spec.js
git commit -m "test(ui): fail the build on design-system drift"
```

---

### Task 10: Conventions document and full verification

**Files:**
- Create: `frontend/UI_CONVENTIONS.md`

**Interfaces:**
- Consumes: everything above.
- Produces: the written rules that the Task 9 guardrail enforces mechanically.

- [ ] **Step 1: Write the conventions**

Create `frontend/UI_CONVENTIONS.md`:

```markdown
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
component. `UiButton` carries `variant` (primary/secondary/ghost/danger) and
`size` (sm/md). Adding `variant="warning"` is right; adding `UiWarningButton`
is not.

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
```

- [ ] **Step 2: Run both full suites**

```bash
cd frontend && npm run test && npm run build
cd ../backend && ./.venv/Scripts/python.exe -m pytest -q
```

Expected: 57 frontend tests pass, build succeeds, 110 backend tests pass.

- [ ] **Step 3: Rebuild and verify every screen in the browser**

```bash
cd .. && docker compose up -d --build frontend
```

Walk all five screens at `http://localhost:8080` and confirm against the Task 1 baseline:

- **Login** — card unchanged; inputs and submit button unchanged.
- **Matchup** — Choose and the red ⊘ button unchanged; collection dropdown now styled; voting still advances the pair.
- **Leaderboard** — Tiers/List toggle looks and behaves as before; export links are bordered buttons rather than raw blue links; "Mark as experienced" is styled; the not-interacted-with section still expands.
- **Collections** — Rename/Delete/Save/Cancel styled, Delete reads as destructive; create form works.
- **Import** — cards consistent; target-collection picker styled; manual add and file upload still work.

Check the browser console is clean on each screen.

- [ ] **Step 4: Commit**

```bash
git add frontend/UI_CONVENTIONS.md
git commit -m "docs(ui): add UI conventions"
```

---

## Self-Review

**Spec coverage.** §3.1 base layer → Task 1. §3.2 primitives → Tasks 2-4. §3.3 `CollectionPicker` → Task 5. §3.4 tokens → Tasks 1 and 8. §4 refactor map → Tasks 6-8 (all 13 rows covered). §5 guardrail → Task 9. §6 conventions → Task 10. §7 testing → the test steps throughout, plus Task 10 Step 3's visual pass. §8 out-of-scope items appear in no task.

**Known deviations from the spec, both deliberate:**

1. The spec's refactor map says `LeaderboardView`'s export anchors become `UiButton`. They cannot — a download needs a real `<a href download>`, and `UiButton` renders a `<button>`. Task 6 Step 2 uses a styled `.export-link` anchor instead and says why inline.
2. The spec says views contain no bare elements. `ImportView` keeps `<input type="file">` and two `<select name="...">` elements because its submit handlers read them via `form.file.files` and `form.media_type.value`; converting them would change behavior, which the constraints forbid. Task 9 Step 2 handles the resulting guardrail exception explicitly.

**Type consistency.** `UiButton` props `variant`/`size`; `UiSelect` props `modelValue`/`options` with `{ value, label }` entries, used identically by `SegmentedControl` and `CollectionPicker`; `CollectionPicker` prop `showMediaType` (kebab-cased `show-media-type` in templates) and event `change`, consumed by `LeaderboardView` (Task 6) and `MatchupView`/`ImportView` (Task 7). `collections.select(id)` and `collections.items` match `src/stores/collections.js` as it exists today.

**Test-count arithmetic.** 40 existing → +5 (Task 2) → +6 (Task 3) → +3 (Task 5) = 54 through Task 8 → +3 (Task 9) = 57 at completion.
