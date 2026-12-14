<script setup>
import { computed, onMounted, ref } from 'vue'

import { get, patch, post } from '../api/client'
import * as collectionsApi from '../api/collections'
import CollectionPicker from '../components/CollectionPicker.vue'
import LeaderboardListRow from '../components/LeaderboardListRow.vue'
import NoCollectionsNotice from '../components/NoCollectionsNotice.vue'
import SkippedTile from '../components/SkippedTile.vue'
import LeaderboardTierRow from '../components/LeaderboardTierRow.vue'
import TagFilterChip from '../components/TagFilterChip.vue'
import { useDragReorder } from '../composables/useDragReorder'
import { useCollectionsStore } from '../stores/collections'
import SegmentedControl from '../ui/SegmentedControl.vue'
import UiButton from '../ui/UiButton.vue'

const TIER_ORDER = ['S', 'A', 'B', 'C', 'D']

const collections = useCollectionsStore()
const ranked = ref([])
const notExperienced = ref([])
const tag = ref(null)
const view = ref('tiers')
const resetting = ref(false)
const moving = ref(false)
const listEl = ref(null)
const error = ref('')

// "Not interacted with" is jargon; say what the collection actually holds.
const SKIPPED_LABELS = {
  movie: 'Not watched',
  tv: 'Not watched',
  game: 'Not played',
  book: 'Not read',
}

const skippedLabel = computed(
  () => SKIPPED_LABELS[collections.selected?.media_type] || 'Not experienced',
)

async function resetNotExperienced() {
  if (!collections.selectedId) return
  resetting.value = true
  error.value = ''
  try {
    await collectionsApi.resetNotExperienced(collections.selectedId)
    await load()
  } catch (err) {
    error.value = err.body?.detail || 'Could not put those items back.'
  } finally {
    resetting.value = false
  }
}

const VIEW_OPTIONS = [
  { value: 'tiers', label: 'Tiers' },
  { value: 'list', label: 'List' },
]

const tierGroups = computed(() =>
  TIER_ORDER.map((tierLetter) => ({
    tierLetter,
    entries: ranked.value.filter((entry) => entry.tier === tierLetter),
  })).filter((group) => group.entries.length > 0),
)

function onCollectionChange() {
  // Tags are per collection, so stale suggestions would point at a collection
  // the user has just navigated away from.
  collections.loadTags()
  load()
}

async function load() {
  if (!collections.selectedId) return
  const params = new URLSearchParams({ collection_id: collections.selectedId })
  if (tag.value) params.set('tag', tag.value)
  error.value = ''
  try {
    const board = await get(`/leaderboard?${params.toString()}`)
    // Defaulted rather than assigned straight through: both are read as
    // arrays by a computed and by the template, so an unexpected response
    // shape took down the render with an unhandled error rather than showing
    // anything useful.
    ranked.value = board?.ranked ?? []
    notExperienced.value = board?.not_experienced ?? []
  } catch (err) {
    ranked.value = []
    notExperienced.value = []
    error.value = err.body?.detail || 'Could not load the leaderboard.'
  }
}

async function markExperienced(itemId) {
  try {
    await patch(`/media/${itemId}/stats?collection_id=${collections.selectedId}`, {
      not_experienced: false,
    })
  } catch (err) {
    error.value = err.body?.detail || 'Could not put that item back.'
    return
  }
  await load()
}

// The server answers a move with the whole updated board, so the list is
// replaced rather than patched locally.
async function rearrange(path, body, failure) {
  moving.value = true
  error.value = ''
  try {
    const board = await post(path, { collection_id: collections.selectedId, tag: tag.value, ...body })
    ranked.value = board?.ranked ?? []
    notExperienced.value = board?.not_experienced ?? []
  } catch (err) {
    error.value = err.body?.detail || failure
  } finally {
    moving.value = false
  }
}

function moveEntry(fromIndex, position) {
  const entry = ranked.value[fromIndex]
  if (!entry || position < 0 || position >= ranked.value.length || position === fromIndex) return
  // Shown in its new place straight away; the server's board replaces this
  // moments later with the real scores.
  const reordered = ranked.value.filter((_, i) => i !== fromIndex)
  reordered.splice(position, 0, entry)
  ranked.value = reordered
  rearrange('/leaderboard/move', { media_item_id: entry.id, position }, 'Could not move that title.')
}

const drag = useDragReorder({
  rows: () => Array.from(listEl.value?.querySelectorAll('.list-row') ?? []),
  onDrop: moveEntry,
})

function rowClasses(index) {
  const gap = drag.indicatorGap()
  return {
    dragging: drag.dragIndex.value === index,
    'drop-before': gap === index,
    'drop-after': gap === ranked.value.length && index === ranked.value.length - 1,
  }
}

const unpinEntry = (entry) =>
  rearrange('/leaderboard/unpin', { media_item_id: entry.id }, 'Could not reset that title.')

function exportUrl(format) {
  const params = new URLSearchParams({ format, collection_id: collections.selectedId })
  if (tag.value) params.set('tag', tag.value)
  return `/api/export?${params.toString()}`
}

onMounted(async () => {
  if (!collections.loaded) await collections.load()
  collections.loadTags()
  load()
})
</script>

<template>
  <div class="leaderboard-view">
    <header class="header-bar">
      <h2>Leaderboard</h2>
      <CollectionPicker @change="onCollectionChange" />
      <TagFilterChip :suggestions="collections.tags" :tag="tag" @clear="tag = null; load()" @update:tag="(value) => { tag = value; load() }" />
      <SegmentedControl v-model="view" :options="VIEW_OPTIONS" class="view-toggle" />
      <UiButton class="export-link" variant="ghost" :href="exportUrl('markdown')" download>Export Markdown</UiButton>
      <UiButton class="export-link" variant="ghost" :href="exportUrl('json')" download>Export JSON</UiButton>
    </header>

    <p v-if="error" class="error">{{ error }}</p>

    <NoCollectionsNotice v-if="collections.loaded && collections.items.length === 0" />

    <div v-else-if="view === 'tiers'" class="tier-rows">
      <LeaderboardTierRow
        v-for="group in tierGroups"
        :key="group.tierLetter"
        :tier-letter="group.tierLetter"
        :entries="group.entries"
      />

      <section v-if="notExperienced.length > 0" class="skipped-section">
        <div class="skipped-header">
          <span class="skipped-label">{{ skippedLabel }}</span>
          <span class="skipped-count">{{ notExperienced.length }} set aside · unranked until put back</span>
          <UiButton
            variant="ghost"
            size="sm"
            class="reset-not-experienced"
            :disabled="resetting"
            @click="resetNotExperienced"
          >
            Put them all back
          </UiButton>
        </div>

        <ul class="skipped-grid">
          <SkippedTile
            v-for="entry in notExperienced"
            :key="entry.id"
            :entry="entry"
            @put-back="markExperienced"
          />
        </ul>
      </section>
    </div>

    <div v-else ref="listEl" class="list-rows">
      <p v-if="ranked.length > 1" class="reorder-hint">
        Drag a title to move it by hand. Moved titles are marked, with the matchup score in brackets.
      </p>
      <LeaderboardListRow
        v-for="(entry, index) in ranked"
        :key="entry.id"
        :entry="entry"
        :rank="index + 1"
        :reorderable="ranked.length > 1"
        :busy="moving"
        :class="rowClasses(index)"
        @pointerdown="(event) => !moving && drag.press(event, index)"
        @nudge="(step) => moveEntry(index, index + step)"
        @unpin="unpinEntry(entry)"
      />
    </div>
  </div>
</template>

<style scoped>
.leaderboard-view {
  padding: 24px;
}

.header-bar {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-hairline);
  margin-bottom: 20px;
}

.header-bar h2 {
  font-family: var(--font-display);
  font-size: 18px;
  margin: 0;
  margin-right: auto;
}

.export-link {
  text-decoration: none;
}

.tier-rows,
.list-rows {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.reorder-hint {
  margin: 0;
  font-size: 12px;
  color: var(--text-faint);
}

.not-experienced-toggle {
  align-self: flex-start;
}

.error {
  margin: 0 0 14px;
  color: var(--danger-text);
  font-size: 12.5px;
}

.skipped-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 8px;
  padding-top: 18px;
  border-top: 1px dashed var(--border-button);
}

.skipped-header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.skipped-label {
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 13px;
  padding: 4px 10px;
  border-radius: var(--radius-chip);
  background: var(--danger-tint);
  color: var(--danger-text);
}

.skipped-count {
  font-size: 12.5px;
  color: var(--text-muted);
  margin-right: auto;
}

.skipped-grid {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
  gap: 12px;
  /* A long backlog would otherwise run to hundreds of tiles and bury the
     tiers above it. */
  max-height: 560px;
  overflow-y: auto;
}

@media (max-width: 768px) {
  /* Three across on a phone rather than two oversized posters. */
  .skipped-grid {
    grid-template-columns: repeat(auto-fill, minmax(92px, 1fr));
    gap: 8px;
  }
}
</style>
