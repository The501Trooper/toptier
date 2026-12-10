<script setup>
import { usePosterFallback } from '../composables/usePosterFallback'
import { titleWithYear } from '../composables/titleWithYear'
import UiButton from '../ui/UiButton.vue'
import MovedIcon from './MovedIcon.vue'
import TierBadge from './TierBadge.vue'

defineProps({
  entry: { type: Object, required: true },
  rank: { type: Number, required: true },
  // Shows the drag handle. The dragging itself is run by the list, which is
  // the only thing that knows where the other rows are.
  reorderable: { type: Boolean, default: false },
  busy: { type: Boolean, default: false },
})

// nudge: the handle's arrow keys, moving one place without a pointer.
defineEmits(['nudge', 'unpin'])

const { showPoster, markFailed } = usePosterFallback()
</script>

<template>
  <div class="list-row" :class="{ reorderable }">
    <UiButton
      v-if="reorderable"
      variant="plain"
      class="drag-handle"
      :disabled="busy"
      :aria-label="`Reorder ${titleWithYear(entry)}. Drag, or use the up and down arrow keys.`"
      title="Drag to reorder"
      @keydown.up.prevent="$emit('nudge', -1)"
      @keydown.down.prevent="$emit('nudge', 1)"
    >
      <svg viewBox="0 0 10 16" width="10" height="16" aria-hidden="true" focusable="false">
        <g fill="currentColor">
          <circle cx="2.5" cy="3" r="1.4" /><circle cx="7.5" cy="3" r="1.4" />
          <circle cx="2.5" cy="8" r="1.4" /><circle cx="7.5" cy="8" r="1.4" />
          <circle cx="2.5" cy="13" r="1.4" /><circle cx="7.5" cy="13" r="1.4" />
        </g>
      </svg>
    </UiButton>
    <span class="rank" :class="{ top: rank <= 3 }">{{ rank }}</span>
    <img
      v-if="showPoster(entry.poster_url)"
      :src="entry.poster_url"
      :alt="titleWithYear(entry)"
      class="thumb"
      @error="markFailed(entry.poster_url)"
    />
    <div v-else class="thumb-placeholder">{{ entry.media_type }}</div>
    <div class="info">
      <span class="title">{{ entry.title }}<span v-if="entry.year" class="year">{{ entry.year }}</span></span>
      <span class="subline">{{ entry.media_type }} · {{ entry.tags?.join(', ') }}</span>
    </div>
    <TierBadge :tier="entry.tier" />
    <div class="score">
      <span class="score-line">
        <MovedIcon v-if="entry.moved" :algorithm-rating="entry.algorithm_rating" />
        <span class="elo">{{ Math.round(entry.elo_rating) }}</span>
        <span v-if="entry.moved" class="algorithm" title="Score from matchups">({{ Math.round(entry.algorithm_rating) }})</span>
      </span>
    </div>
    <UiButton
      v-if="entry.moved"
      size="sm"
      variant="ghost"
      class="unpin"
      :disabled="busy"
      :aria-label="`Reset ${titleWithYear(entry)} to where matchups place it`"
      title="Undo the manual move"
      @click="$emit('unpin')"
    >
      Reset
    </UiButton>
  </div>
</template>

<style scoped>
.list-row {
  display: flex;
  align-items: center;
  gap: 12px;
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 8px 14px;
}

.rank {
  flex: 0 0 24px;
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 15px;
  color: var(--text-muted);
  text-align: center;
}

.rank.top {
  color: var(--tier-s);
}

.thumb,
.thumb-placeholder {
  flex: 0 0 38px;
  width: 38px;
  height: 56px;
  border-radius: 6px;
  object-fit: cover;
  background: var(--bg-raised);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 9px;
  color: var(--text-faint);
}

.info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.title {
  color: var(--text-primary);
  font-size: 13.5px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.title .year {
  margin-left: 6px;
  color: var(--text-faint);
}

.subline {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-faint);
  text-transform: uppercase;
}

.score {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  flex: 0 0 auto;
  min-width: 50px;
}

.score-line {
  display: flex;
  align-items: center;
  gap: 5px;
}

.elo {
  font-family: var(--font-mono);
  font-weight: 600;
  font-size: 14px;
  color: var(--text-primary);
  text-align: right;
}

.algorithm {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-faint);
}

.list-row.reorderable {
  cursor: grab;
  user-select: none;
}

/* Touch scrolling is left alone everywhere but the handle, so a swipe across
   the list still scrolls it. */
.drag-handle {
  touch-action: none;
  cursor: grab;
  color: var(--text-faint);
  padding: 6px 2px;
}

.drag-handle:hover,
.drag-handle:focus-visible {
  color: var(--text-primary);
}

.list-row.dragging {
  opacity: 0.45;
}

/* Where the dragged row would land. */
.list-row.drop-before {
  box-shadow: 0 -3px 0 0 var(--accent);
}

.list-row.drop-after {
  box-shadow: 0 3px 0 0 var(--accent);
}
</style>
