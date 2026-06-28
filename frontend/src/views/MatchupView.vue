<script setup>
import { onBeforeUnmount, onMounted } from 'vue'

import MatchupCard from '../components/MatchupCard.vue'
import SegmentedControl from '../components/SegmentedControl.vue'
import TagFilterChip from '../components/TagFilterChip.vue'
import { useMatchupStore } from '../stores/matchup'

const MEDIA_TYPE_OPTIONS = [
  { value: '', label: 'All' },
  { value: 'movie', label: 'Movies' },
  { value: 'tv', label: 'TV' },
  { value: 'game', label: 'Games' },
  { value: 'book', label: 'Books' },
]

const matchup = useMatchupStore()

onMounted(() => {
  matchup.loadMatchup()
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})

function setMediaType(value) {
  matchup.setFilters(value, matchup.tagFilter)
  matchup.loadMatchup()
}

function setTag(value) {
  matchup.setFilters(matchup.mediaTypeFilter, value)
  matchup.loadMatchup()
}

function pick(winnerId) {
  const loserId = matchup.items.find((item) => item.id !== winnerId)?.id
  if (loserId === undefined) return
  matchup.submitWinner(winnerId, loserId)
}

function notExperienced(itemId) {
  matchup.submitNotExperienced(itemId)
}

function skip() {
  matchup.loadMatchup()
}

function handleKeydown(event) {
  if (matchup.items.length < 2) return
  if (event.key === 'ArrowLeft') pick(matchup.items[0].id)
  else if (event.key === 'ArrowRight') pick(matchup.items[1].id)
  else if (event.key.toLowerCase() === 's') skip()
}
</script>

<template>
  <div class="matchup-view">
    <header class="filter-bar">
      <SegmentedControl :model-value="matchup.mediaTypeFilter || ''" :options="MEDIA_TYPE_OPTIONS" @update:model-value="setMediaType" />
      <TagFilterChip
        :tag="matchup.tagFilter"
        @clear="setTag(null)"
        @update:tag="setTag"
      />
    </header>

    <p v-if="matchup.error" class="error">{{ matchup.error }}</p>

    <div v-else class="vs-area">
      <template v-for="(item, index) in matchup.items" :key="item.id">
        <MatchupCard :item="item" @pick="pick" @not-experienced="notExperienced" />
        <div v-if="index === 0" class="vs-divider"><span class="vs-badge">VS</span></div>
      </template>
    </div>

    <footer class="control-bar">
      <button type="button" class="skip-button" @click="skip">↻ Skip matchup</button>
      <router-link :to="{ name: 'leaderboard' }" class="exit-link">Exit — progress saved</router-link>
      <span class="keyboard-hint">← / →  vote · S  skip</span>
    </footer>
  </div>
</template>

<style scoped>
.matchup-view {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.filter-bar {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 15px 24px;
  border-bottom: 1px solid var(--border-hairline);
}

.vs-area {
  flex: 1;
  display: flex;
  align-items: stretch;
  gap: 0;
  padding: 28px;
}

.vs-divider {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 80px;
}

.vs-badge {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: var(--bg-raised);
  border: 1px solid var(--border-button);
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 16px;
}

.control-bar {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 18px;
  padding: 16px;
  border-top: 1px solid var(--border-hairline);
}

.skip-button,
.exit-link {
  background: transparent;
  border: 1px solid var(--border-button);
  color: var(--text-muted);
  border-radius: 9px;
  padding: 8px 14px;
  font-size: 13px;
  cursor: pointer;
  text-decoration: none;
}

.keyboard-hint {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-faint);
}

.error {
  padding: 24px;
  color: var(--danger-text);
}

@media (max-width: 768px) {
  .vs-area {
    flex-direction: column;
  }

  .vs-divider {
    width: auto;
    height: 40px;
  }
}
</style>
