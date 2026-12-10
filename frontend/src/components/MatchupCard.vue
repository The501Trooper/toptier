<script setup>
import { nextTick, onMounted, ref, watch } from 'vue'

import { usePosterFallback } from '../composables/usePosterFallback'
import { titleWithYear } from '../composables/titleWithYear'
import UiButton from '../ui/UiButton.vue'

const props = defineProps({
  item: { type: Object, required: true },
  selected: { type: Boolean, default: false },
})

const emit = defineEmits(['pick', 'not-experienced'])

const { showPoster, markFailed } = usePosterFallback()

const summaryEl = ref(null)
const summaryExpanded = ref(false)
const summaryClipped = ref(false)

// Descriptions run from a sentence to several thousand characters — a RAWG
// game blurb can be forty lines — so they are clamped and only offer an
// expander when there is genuinely more to read. Measured rather than guessed
// from length, since the same text wraps differently at different widths.
function measureSummary() {
  const el = summaryEl.value
  summaryClipped.value = el ? el.scrollHeight - el.clientHeight > 1 : false
}

onMounted(() => nextTick(measureSummary))

watch(
  () => props.item.id,
  async () => {
    // A new pair should not arrive pre-expanded, pushing Choose down before
    // the reader has got to it.
    summaryExpanded.value = false
    await nextTick()
    measureSummary()
  },
)
</script>

<template>
  <div class="matchup-card" :class="{ selected }">
    <img
      v-if="showPoster(item.poster_url)"
      :src="item.poster_url"
      :alt="titleWithYear(item)"
      class="poster"
      @error="markFailed(item.poster_url)"
    />
    <div v-else class="poster-placeholder">{{ item.media_type }}</div>

    <div class="metadata">
      <div class="text-block">
        <div class="title-row">
          <h3>
            {{ item.title }}<span v-if="item.year" class="year">{{ item.year }}</span>
          </h3>
          <span class="type-chip">{{ item.media_type }}</span>
        </div>
        <div v-if="item.tags?.length" class="tags">
          <span v-for="tag in item.tags" :key="tag" class="tag">{{ tag }}</span>
        </div>
        <p
          v-if="item.summary"
          ref="summaryEl"
          class="summary"
          :class="{ expanded: summaryExpanded }"
        >
          {{ item.summary }}
        </p>
        <UiButton
          v-if="summaryClipped"
          variant="plain"
          class="summary-toggle"
          @click.stop="summaryExpanded = !summaryExpanded"
        >
          {{ summaryExpanded ? 'Show less' : 'Show more' }}
        </UiButton>
      </div>

      <div class="action-row">
        <UiButton
          variant="outline"
          class="choose-button"
          :class="{ filled: selected }"
          @click.stop="emit('pick', item.id)"
        >
          Choose
        </UiButton>
        <UiButton
          variant="danger"
          size="sm"
          class="not-experienced-button"
          title="Haven't watched/read/played this"
          aria-label="Haven't watched/read/played this"
          @click.stop="emit('not-experienced', item.id)"
        >
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="9" />
            <line x1="5.5" y1="18.5" x2="18.5" y2="5.5" />
          </svg>
        </UiButton>
      </div>
    </div>
  </div>
</template>

<style scoped>
.matchup-card {
  display: flex;
  flex-direction: row;
  min-height: 320px;
  background: var(--bg-panel);
  border: 1px solid var(--border-button);
  border-radius: var(--radius-card-lg);
  overflow: hidden;
  flex: 1;
}

.matchup-card:hover,
.matchup-card.selected {
  border-color: var(--accent);
  background: var(--bg-card-hover);
}

/* Desktop lays the card out horizontally: a portrait poster beside the text.
   A full-width poster cannot show cover art honestly here — at ~640px per
   card, any sensible portrait ratio is over 900px tall and pushes Choose off
   the screen, while a short fixed height crops the artwork to a strip. Giving
   the poster its own column solves both, and fills the space that a short
   summary used to leave empty. */
.poster,
.poster-placeholder {
  flex: 0 0 auto;
  width: clamp(150px, 32%, 230px);
  /* A real poster ratio, pinned to the top rather than stretched: letting the
     poster fill the card's height would crop the sides right back off again
     whenever the card is taller than the artwork. */
  aspect-ratio: 2 / 3;
  align-self: flex-start;
  object-fit: cover;
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 0 8px;
  background: var(--bg-raised);
  color: var(--text-faint);
  font-family: var(--font-mono);
  text-transform: uppercase;
  font-size: 11px;
}

.metadata {
  flex: 1;
  min-width: 0;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 11px;
}

/* The poster sets the card's height, so a title with no summary would leave a
   slab of nothing above the button. Centring the text in whatever room is left
   absorbs that, while the button stays pinned so both cards' Choose line up
   however much each has to say. */
.text-block {
  display: flex;
  flex-direction: column;
  gap: 11px;
  margin-block: auto;
}

.title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.title-row h3 {
  margin: 0;
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 19px;
  letter-spacing: -0.3px;
  color: var(--text-primary);
}

.title-row h3 .year {
  margin-left: 8px;
  font-weight: 400;
  color: var(--text-muted);
}

.type-chip {
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  color: var(--accent-text);
  background: var(--accent-tint);
  padding: 3px 7px;
  border-radius: 6px;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.tag {
  background: var(--bg-raised-2);
  color: var(--text-muted);
  border-radius: var(--radius-chip);
  padding: 3px 9px;
  font-size: 11.5px;
}

.summary {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--text-muted);
  display: -webkit-box;
  -webkit-line-clamp: 5;
  line-clamp: 5;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.summary.expanded {
  display: block;
  -webkit-line-clamp: unset;
  line-clamp: unset;
  /* Bounded even when expanded: the longest description in this library runs
     past six thousand characters, which would otherwise dwarf the poster. */
  max-height: 300px;
  overflow-y: auto;
}

.summary-toggle {
  align-self: flex-start;
  font-size: 12px;
  color: var(--accent-text);
}

.action-row {
  display: flex;
  gap: 8px;
}

.choose-button {
  flex: 1;
  padding: 9px 0;
  font-size: 13.5px;
}

.choose-button.filled {
  background: var(--accent);
  color: var(--text-on-accent);
}

.not-experienced-button {
  flex: 0 0 auto;
  width: 38px;
  display: flex;
  align-items: center;
  justify-content: center;
}

@media (max-width: 768px) {
  /* Both candidates have to be on screen at once — a comparison you have to
     scroll between is not a comparison. The cards stack here, so the height
     budget is roughly (viewport - filter bar - divider - control bar - tab
     bar) / 2, about 310px per card on a short phone. Poster-on-top spent all
     of that on the artwork alone, so the row layout stays and the poster
     shrinks: 150px wide keeps a true 2:3 at 225px tall and leaves the card
     shorter than the budget even with three lines of summary. */
  .matchup-card {
    min-height: 0;
    /* flex: 1 grows along the container's main axis. Desktop's row makes that
       width, but the stacked column here makes it height, so each card
       stretched to fill the page and the second one fell below the fold. */
    flex: 0 0 auto;
    align-self: stretch;
  }

  .poster,
  .poster-placeholder {
    width: clamp(104px, 34%, 150px);
  }

  .metadata {
    padding: 14px;
    gap: 9px;
  }

  .title-row h3 {
    font-size: 17px;
  }

  /* Enough summary to judge by, without it setting the card's height. */
  .summary {
    display: -webkit-box;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
}
</style>