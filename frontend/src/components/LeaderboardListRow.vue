<script setup>
import { usePosterFallback } from '../composables/usePosterFallback'
import TierBadge from './TierBadge.vue'

defineProps({
  entry: { type: Object, required: true },
  rank: { type: Number, required: true },
})

const { showPoster, markFailed } = usePosterFallback()
</script>

<template>
  <div class="list-row">
    <span class="rank" :class="{ top: rank <= 3 }">{{ rank }}</span>
    <img
      v-if="showPoster(entry.poster_url)"
      :src="entry.poster_url"
      :alt="entry.title"
      class="thumb"
      @error="markFailed(entry.poster_url)"
    />
    <div v-else class="thumb-placeholder">{{ entry.media_type }}</div>
    <div class="info">
      <span class="title">{{ entry.title }}</span>
      <span class="subline">{{ entry.media_type }} · {{ entry.tags?.join(', ') }}</span>
    </div>
    <TierBadge :tier="entry.tier" />
    <span class="elo">{{ Math.round(entry.elo_rating) }}</span>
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

.subline {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-faint);
  text-transform: uppercase;
}

.elo {
  font-family: var(--font-mono);
  font-weight: 600;
  font-size: 14px;
  color: var(--text-primary);
  text-align: right;
  flex: 0 0 50px;
}
</style>
