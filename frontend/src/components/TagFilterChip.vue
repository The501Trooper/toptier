<script setup>
import { ref } from 'vue'

const props = defineProps({
  tag: { type: String, default: null },
})

const emit = defineEmits(['clear', 'update:tag'])

const editing = ref(false)
const draft = ref('')

function openEditor() {
  draft.value = props.tag || ''
  editing.value = true
}

function applyEditor() {
  emit('update:tag', draft.value.trim() || null)
  editing.value = false
}
</script>

<template>
  <div class="tag-filter">
    <span v-if="tag" class="tag-chip">
      {{ tag }}
      <button type="button" class="tag-chip-remove" @click="emit('clear')">✕</button>
    </span>
    <button type="button" class="tags-trigger" @click="openEditor">Tags ▾</button>
    <input
      v-if="editing"
      v-model="draft"
      type="text"
      placeholder="tag name"
      @keyup.enter="applyEditor"
      @blur="applyEditor"
    />
  </div>
</template>

<style scoped>
.tag-filter {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.tag-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: var(--tag-bg);
  border: 1px solid var(--tag-border);
  color: var(--tag-text);
  border-radius: var(--radius-chip);
  padding: 4px 10px;
  font-size: 12px;
}

.tag-chip-remove {
  background: none;
  border: none;
  color: inherit;
  cursor: pointer;
  padding: 0;
  font-size: 11px;
}

.tags-trigger {
  background: transparent;
  border: 1px solid var(--border-button);
  color: var(--text-muted);
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 12px;
  cursor: pointer;
}

.tag-filter input {
  background: var(--bg-input);
  border: 1px solid var(--border-button);
  color: var(--text-primary);
  border-radius: var(--radius-chip);
  padding: 4px 8px;
  font-size: 12px;
}
</style>
