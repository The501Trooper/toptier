<script setup>
import { onBeforeUnmount, onMounted } from 'vue'

import CollectionPicker from '../components/CollectionPicker.vue'
import MatchupCard from '../components/MatchupCard.vue'
import NoCollectionsNotice from '../components/NoCollectionsNotice.vue'
import TagFilterChip from '../components/TagFilterChip.vue'
import { useCollectionsStore } from '../stores/collections'
import { useMatchupStore } from '../stores/matchup'
import UiButton from '../ui/UiButton.vue'

const matchup = useMatchupStore()
const collections = useCollectionsStore()

onMounted(async () => {
  if (!collections.loaded) await collections.load()
  collections.loadTags()
  matchup.loadMatchup()
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})

function onCollectionChange() {
  // Tags are per collection, so stale suggestions would point at a collection
  // the user has just navigated away from.
  collections.loadTags()
  matchup.loadMatchup()
}

function setTag(value) {
  matchup.setTag(value)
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

function undo() {
  matchup.undo()
}

function skip() {
  matchup.loadMatchup()
}

function handleKeydown(event) {
  // Typing "u" or "s" into the tag filter is not a shortcut.
  if (event.target?.closest?.('input, textarea, select, [contenteditable="true"]')) return
  // Checked before the pair guard: the misclick being undone may have been
  // the one that left no pair to show.
  if (event.key.toLowerCase() === 'u' || ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z')) {
    event.preventDefault()
    undo()
    return
  }
  if (matchup.items.length < 2) return
  if (event.key === 'ArrowLeft') pick(matchup.items[0].id)
  else if (event.key === 'ArrowRight') pick(matchup.items[1].id)
  else if (event.key.toLowerCase() === 's') skip()
}
</script>

<template>
  <div class="matchup-view">
    <header class="filter-bar">
      <CollectionPicker @change="onCollectionChange" />
      <TagFilterChip
        :suggestions="collections.tags"
        :tag="matchup.tagFilter"
        @clear="setTag(null)"
        @update:tag="setTag"
      />
    </header>

    <NoCollectionsNotice v-if="collections.loaded && collections.items.length === 0" />

    <p v-else-if="matchup.error" class="error">{{ matchup.error }}</p>

    <div v-else class="vs-area">
      <template v-for="(item, index) in matchup.items" :key="item.id">
        <MatchupCard :item="item" @pick="pick" @not-experienced="notExperienced" />
        <div v-if="index === 0" class="vs-divider"><span class="vs-badge">VS</span></div>
      </template>
    </div>

    <footer class="control-bar">
      <UiButton variant="ghost" class="undo-button" :disabled="!matchup.canUndo" @click="undo">↶ Undo last pick</UiButton>
      <UiButton variant="ghost" @click="skip">↻ Skip matchup</UiButton>
      <router-link :to="{ name: 'leaderboard' }" class="exit-link">Exit — progress saved</router-link>
      <span class="keyboard-hint">← / →  vote · S  skip · U  undo</span>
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
  /* Cards take their height from the poster, not from the window — stretching
     them to fill a tall viewport is what left the dead space under the text —
     and the row centres so the leftover height sits evenly above and below
     rather than all in one slab underneath. */
  align-items: center;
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
  flex-wrap: wrap;
  gap: 18px;
  padding: 16px;
  border-top: 1px solid var(--border-hairline);
}

.control-bar > * {
  /* Wrap whole controls onto a new line on a narrow screen, never their
     labels mid-phrase. */
  white-space: nowrap;
}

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
    height: 34px;
  }

  .vs-area {
    padding: 16px;
    gap: 4px;
  }

  /* No physical keyboard to hint at, and the room is better spent keeping
     both candidates on screen. */
  .keyboard-hint {
    display: none;
  }

  .control-bar {
    padding: 10px 16px;
    gap: 8px;
  }
}
</style>
