<script setup>
import { usePosterFallback } from '../composables/usePosterFallback'
import { titleWithYear } from '../composables/titleWithYear'
import MovedIcon from './MovedIcon.vue'

// Must match backend/app/tier.py.
const TIER_FLOORS = { S: '>1800', A: '1600+', B: '1400+', C: '1200+', D: '<1200' }

defineProps({
  tierLetter: { type: String, default: null },
  label: { type: String, default: null },
  entries: { type: Array, required: true },
  danger: { type: Boolean, default: false },
})

const { showPoster, markFailed } = usePosterFallback()
</script>

<template>
  <div class="tier-row" :class="{ danger }">
    <div class="tier-label" :class="tierLetter ? `tier-${tierLetter.toLowerCase()}` : ''">
      <span class="tier-letter">{{ label || tierLetter }}</span>
      <span v-if="tierLetter" class="tier-floor">{{ TIER_FLOORS[tierLetter] }}</span>
    </div>
    <div class="tier-track">
      <div v-for="(entry, index) in entries" :key="entry.id" class="poster-thumb">
        <span v-if="tierLetter === 'S' && index < 3" class="rank-badge">{{ index + 1 }}</span>
        <img
          v-if="showPoster(entry.poster_url)"
          :src="entry.poster_url"
          :alt="titleWithYear(entry)"
          @error="markFailed(entry.poster_url)"
        />
        <div v-else class="poster-thumb-placeholder">{{ titleWithYear(entry) }}</div>
        <span v-if="entry.moved" class="moved-badge">
          <MovedIcon :algorithm-rating="entry.algorithm_rating" />
        </span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tier-row {
  display: flex;
  gap: 14px;
  align-items: flex-start;
}

.tier-label {
  flex: 0 0 64px;
  width: 64px;
  height: 78px;
  border-radius: var(--radius-card);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
}

.tier-letter {
  font-weight: 700;
  font-size: 20px;
}

.tier-floor {
  font-family: var(--font-mono);
  font-size: 10px;
  opacity: 0.8;
}

.tier-label.tier-s {
  background: color-mix(in srgb, var(--tier-s) 16%, transparent);
  color: var(--tier-s);
}
.tier-label.tier-a {
  background: color-mix(in srgb, var(--tier-a) 16%, transparent);
  color: var(--tier-a);
}
.tier-label.tier-b {
  background: color-mix(in srgb, var(--tier-b) 16%, transparent);
  color: var(--tier-b);
}
.tier-label.tier-c {
  background: color-mix(in srgb, var(--tier-c) 16%, transparent);
  color: var(--tier-c);
}
.tier-label.tier-d {
  background: color-mix(in srgb, var(--tier-d) 16%, transparent);
  color: var(--tier-d);
}

.tier-row.danger .tier-label {
  background: var(--danger-tint);
  color: var(--danger-text);
}

.tier-row.danger .tier-letter {
  font-size: 12px;
  text-align: center;
}

.tier-track {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  flex: 1;
  padding-bottom: 4px;
}

.poster-thumb {
  position: relative;
  flex: 0 0 78px;
  width: 78px;
  height: 117px;
  border-radius: 8px;
  overflow: hidden;
  background: var(--bg-raised);
}

.poster-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.poster-thumb-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  font-size: 10px;
  color: var(--text-faint);
  padding: 4px;
}

.moved-badge {
  position: absolute;
  top: 4px;
  right: 4px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--bg-page);
  display: flex;
  align-items: center;
  justify-content: center;
}

.rank-badge {
  position: absolute;
  top: 4px;
  left: 4px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--tier-s);
  color: var(--text-on-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  font-weight: 700;
}
</style>
