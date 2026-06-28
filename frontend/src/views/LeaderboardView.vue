<script setup>
import { computed, onMounted, ref } from 'vue'

import { get, patch } from '../api/client'
import LeaderboardListRow from '../components/LeaderboardListRow.vue'
import LeaderboardTierRow from '../components/LeaderboardTierRow.vue'
import SegmentedControl from '../components/SegmentedControl.vue'
import TagFilterChip from '../components/TagFilterChip.vue'

const MEDIA_TYPE_OPTIONS = [
  { value: '', label: 'All' },
  { value: 'movie', label: 'Movies' },
  { value: 'tv', label: 'TV' },
  { value: 'game', label: 'Games' },
  { value: 'book', label: 'Books' },
]

const TIER_ORDER = ['S', 'A', 'B', 'C']

const ranked = ref([])
const notExperienced = ref([])
const mediaType = ref('')
const tag = ref(null)
const view = ref('tiers')
const notExperiencedExpanded = ref(false)

const tierGroups = computed(() =>
  TIER_ORDER.map((tierLetter) => ({
    tierLetter,
    entries: ranked.value.filter((entry) => entry.tier === tierLetter),
  })).filter((group) => group.entries.length > 0),
)

async function load() {
  const params = new URLSearchParams()
  if (mediaType.value) params.set('media_type', mediaType.value)
  if (tag.value) params.set('tag', tag.value)
  const query = params.toString() ? `?${params.toString()}` : ''
  const board = await get(`/leaderboard${query}`)
  ranked.value = board.ranked
  notExperienced.value = board.not_experienced
}

async function markExperienced(itemId) {
  await patch(`/media/${itemId}/stats`, { not_experienced: false })
  await load()
}

function exportUrl(format) {
  const params = new URLSearchParams({ format })
  if (mediaType.value) params.set('media_type', mediaType.value)
  if (tag.value) params.set('tag', tag.value)
  return `/api/export?${params.toString()}`
}

onMounted(load)
</script>

<template>
  <div class="leaderboard-view">
    <header class="header-bar">
      <h2>Leaderboard</h2>
      <SegmentedControl v-model="mediaType" :options="MEDIA_TYPE_OPTIONS" @update:model-value="load" />
      <TagFilterChip :tag="tag" @clear="tag = null; load()" @update:tag="(value) => { tag = value; load() }" />
      <div class="view-toggle">
        <button type="button" value="tiers" :class="{ active: view === 'tiers' }" @click="view = 'tiers'">
          Tiers
        </button>
        <button type="button" value="list" :class="{ active: view === 'list' }" @click="view = 'list'">
          List
        </button>
      </div>
      <a :href="exportUrl('markdown')" download>Export Markdown</a>
      <a :href="exportUrl('json')" download>Export JSON</a>
    </header>

    <div v-if="view === 'tiers'" class="tier-rows">
      <LeaderboardTierRow
        v-for="group in tierGroups"
        :key="group.tierLetter"
        :tier-letter="group.tierLetter"
        :entries="group.entries"
      />

      <button
        v-if="notExperienced.length > 0 && !notExperiencedExpanded"
        type="button"
        class="not-experienced-toggle"
        @click="notExperiencedExpanded = true"
      >
        Show {{ notExperienced.length }} not interacted with ▾
      </button>

      <LeaderboardTierRow
        v-if="notExperienced.length > 0 && notExperiencedExpanded"
        label="Not interacted with"
        :entries="notExperienced"
        danger
      />

      <ul v-if="notExperienced.length > 0 && notExperiencedExpanded" class="not-experienced-actions">
        <li v-for="entry in notExperienced" :key="entry.id">
          {{ entry.title }}
          <button type="button" @click="markExperienced(entry.id)">Mark as experienced</button>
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

.view-toggle {
  display: inline-flex;
  background: var(--bg-raised);
  border: 1px solid var(--border-button);
  border-radius: 9px;
  padding: 2px;
}

.view-toggle button {
  border: none;
  background: transparent;
  color: var(--text-muted);
  padding: 6px 12px;
  border-radius: 7px;
  font-size: 12.5px;
  cursor: pointer;
}

.view-toggle button.active {
  background: var(--accent);
  color: var(--text-on-accent);
}

.tier-rows,
.list-rows {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.not-experienced-toggle {
  align-self: flex-start;
  background: transparent;
  border: 1px solid var(--border-button);
  color: var(--text-muted);
  border-radius: 9px;
  padding: 7px 12px;
  font-size: 12.5px;
  cursor: pointer;
}

.not-experienced-actions {
  list-style: none;
  padding: 0;
  margin: 0;
  color: var(--text-muted);
  font-size: 12.5px;
}
</style>
