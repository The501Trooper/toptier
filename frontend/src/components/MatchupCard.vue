<script setup>
const props = defineProps({
  item: { type: Object, required: true },
  selected: { type: Boolean, default: false },
})

const emit = defineEmits(['pick', 'not-experienced'])
</script>

<template>
  <div class="matchup-card" :class="{ selected }" @click="emit('pick', item.id)">
    <img v-if="item.poster_url" :src="item.poster_url" :alt="item.title" class="poster" />
    <div v-else class="poster-placeholder">{{ item.media_type }}</div>

    <div class="metadata">
      <div class="title-row">
        <h3>{{ item.title }}</h3>
        <span class="type-chip">{{ item.media_type }}</span>
      </div>
      <div v-if="item.tags?.length" class="tags">
        <span v-for="tag in item.tags" :key="tag" class="tag">{{ tag }}</span>
      </div>
      <p v-if="item.summary" class="summary">{{ item.summary }}</p>

      <button type="button" class="choose-button" :class="{ filled: selected }" @click.stop="emit('pick', item.id)">
        Choose
      </button>
      <button type="button" class="not-experienced-button" @click.stop="emit('not-experienced', item.id)">
        Haven't watched/read/played this
      </button>
    </div>
  </div>
</template>

<style scoped>
.matchup-card {
  display: flex;
  flex-direction: column;
  background: var(--bg-panel);
  border: 1px solid var(--border-button);
  border-radius: var(--radius-card-lg);
  overflow: hidden;
  cursor: pointer;
  flex: 1;
}

.matchup-card:hover,
.matchup-card.selected {
  border-color: var(--accent);
  background: #191d25;
}

.poster,
.poster-placeholder {
  width: 100%;
  height: 300px;
  object-fit: cover;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-raised);
  color: var(--text-faint);
  font-family: var(--font-mono);
  text-transform: uppercase;
  font-size: 11px;
}

.metadata {
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 11px;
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
}

.choose-button {
  width: 100%;
  border-radius: 9px;
  padding: 9px 0;
  font-size: 13.5px;
  cursor: pointer;
  background: transparent;
  border: 1px solid var(--accent);
  color: var(--accent-text);
}

.choose-button.filled {
  background: var(--accent);
  color: var(--text-on-accent);
}

.not-experienced-button {
  width: 100%;
  border-radius: 9px;
  padding: 7px 0;
  font-size: 12px;
  cursor: pointer;
  background: var(--danger-tint);
  border: 1px solid var(--danger);
  color: var(--danger-text);
}
</style>
