<script setup>
import { computed, onMounted, ref } from 'vue'

import { get, patch } from '../api/client'
import * as collectionsApi from '../api/collections'
import CollectionPicker from '../components/CollectionPicker.vue'
import LeaderboardListRow from '../components/LeaderboardListRow.vue'
import NoCollectionsNotice from '../components/NoCollectionsNotice.vue'
import LeaderboardTierRow from '../components/LeaderboardTierRow.vue'
import TagFilterChip from '../components/TagFilterChip.vue'
import { useCollectionsStore } from '../stores/collections'
import SegmentedControl from '../ui/SegmentedControl.vue'
import UiButton from '../ui/UiButton.vue'

const TIER_ORDER = ['S', 'A', 'B', 'C']

const collections = useCollectionsStore()
const ranked = ref([])
const notExperienced = ref([])
const tag = ref(null)
const view = ref('tiers')
const resetting = ref(false)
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

      <div v-if="notExperienced.length > 0" class="skipped-section">
        <div class="skipped-header">
          <span class="skipped-count">{{ notExperienced.length }} skipped</span>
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

        <LeaderboardTierRow :label="skippedLabel" :entries="notExperienced" danger />

        <ul class="not-experienced-actions">
          <li v-for="entry in notExperienced" :key="entry.id" class="skipped-row">
            <span class="skipped-title">{{ entry.title }}</span>
            <UiButton variant="ghost" size="sm" @click="markExperienced(entry.id)">
              Put back
            </UiButton>
          </li>
        </ul>
      </div>
    </div>

    <div v-else class="list-rows">
      <LeaderboardListRow
        v-for="(entry, index) in ranked"
        :key="entry.id"
        :entry="entry"
        :rank="index + 1"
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
  gap: 10px;
}

.skipped-header {
  display: flex;
  align-items: center;
  gap: 10px;
}

.skipped-count {
  font-size: 12.5px;
  color: var(--text-muted);
  margin-right: auto;
}

.skipped-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 3px 0;
}

.skipped-title {
  flex: 1;
  min-width: 0;
}

.not-experienced-actions {
  list-style: none;
  padding: 0;
  margin: 0;
  color: var(--text-muted);
  font-size: 12.5px;
  /* A long backlog would otherwise run to hundreds of rows and bury the
     tiers above it. */
  max-height: 260px;
  overflow-y: auto;
}
</style>
