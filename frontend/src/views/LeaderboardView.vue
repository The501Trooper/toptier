<script setup>
import { computed, onMounted, ref } from 'vue'

import { get, patch } from '../api/client'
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
const notExperiencedExpanded = ref(false)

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
  const board = await get(`/leaderboard?${params.toString()}`)
  ranked.value = board.ranked
  notExperienced.value = board.not_experienced
}

async function markExperienced(itemId) {
  await patch(`/media/${itemId}/stats?collection_id=${collections.selectedId}`, { not_experienced: false })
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

    <NoCollectionsNotice v-if="collections.loaded && collections.items.length === 0" />

    <div v-else-if="view === 'tiers'" class="tier-rows">
      <LeaderboardTierRow
        v-for="group in tierGroups"
        :key="group.tierLetter"
        :tier-letter="group.tierLetter"
        :entries="group.entries"
      />

      <UiButton
        v-if="notExperienced.length > 0 && !notExperiencedExpanded"
        variant="ghost"
        class="not-experienced-toggle"
        @click="notExperiencedExpanded = true"
      >
        Show {{ notExperienced.length }} not interacted with ▾
      </UiButton>

      <LeaderboardTierRow
        v-if="notExperienced.length > 0 && notExperiencedExpanded"
        label="Not interacted with"
        :entries="notExperienced"
        danger
      />

      <ul v-if="notExperienced.length > 0 && notExperiencedExpanded" class="not-experienced-actions">
        <li v-for="entry in notExperienced" :key="entry.id">
          {{ entry.title }}
          <UiButton variant="ghost" size="sm" @click="markExperienced(entry.id)">Mark as experienced</UiButton>
        </li>
      </ul>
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

.not-experienced-actions {
  list-style: none;
  padding: 0;
  margin: 0;
  color: var(--text-muted);
  font-size: 12.5px;
}
</style>
