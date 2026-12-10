<script setup>
import { usePosterFallback } from '../composables/usePosterFallback'
import { titleWithYear } from '../composables/titleWithYear'
import UiButton from '../ui/UiButton.vue'

defineProps({
  entry: { type: Object, required: true },
})

defineEmits(['put-back'])

const { showPoster, markFailed } = usePosterFallback()
</script>

<template>
  <!-- Poster, title and its control share one box. As a poster strip with a
       separate list of buttons underneath, matching a button to its poster
       meant counting along both. -->
  <li class="skipped-tile">
    <div class="skipped-poster">
      <img
        v-if="showPoster(entry.poster_url)"
        :src="entry.poster_url"
        :alt="titleWithYear(entry)"
        @error="markFailed(entry.poster_url)"
      />
      <div v-else class="skipped-poster-placeholder">{{ titleWithYear(entry) }}</div>
    </div>
    <span class="skipped-tile-title" :title="titleWithYear(entry)">{{ titleWithYear(entry) }}</span>
    <UiButton
      variant="secondary"
      size="sm"
      class="put-back"
      :aria-label="`Put back ${titleWithYear(entry)}`"
      @click="$emit('put-back', entry.id)"
    >
      Put back
    </UiButton>
  </li>
</template>

<style scoped>
.skipped-tile {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 8px;
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-chip);
  background: var(--bg-panel);
  min-width: 0;
}

.skipped-tile:hover {
  border-color: var(--border-button);
}

.skipped-poster {
  aspect-ratio: 2 / 3;
  border-radius: 6px;
  overflow: hidden;
  background: var(--bg-raised);
}

.skipped-poster img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  /* Dimmed so the pile reads as set aside rather than as another tier. */
  opacity: 0.6;
  filter: grayscale(0.5);
  transition: opacity 0.15s, filter 0.15s;
}

.skipped-tile:hover .skipped-poster img {
  opacity: 1;
  filter: none;
}

.skipped-poster-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  font-size: 11px;
  color: var(--text-faint);
  padding: 6px;
}

.skipped-tile-title {
  font-size: 12.5px;
  line-height: 1.3;
  color: var(--text-primary);
  /* Two lines, so the buttons line up across a row of tiles. */
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: calc(12.5px * 1.3 * 2);
}

.put-back {
  width: 100%;
  margin-top: auto;
}
</style>
