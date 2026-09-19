<script setup>
import { ref, useId } from 'vue'

import UiButton from '../ui/UiButton.vue'
import UiInput from '../ui/UiInput.vue'

const props = defineProps({
  tag: { type: String, default: null },
  suggestions: { type: Array, default: () => [] },
})

// Scoped so several chips on one page cannot collide on the same list id.
const listId = `tag-suggestions-${useId()}`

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
      <UiButton type="button" variant="plain" class="tag-chip-remove" @click="emit('clear')">✕</UiButton>
    </span>
    <UiButton type="button" variant="ghost" class="tags-trigger" @click="openEditor">Tags ▾</UiButton>
    <template v-if="editing">
      <UiInput
        v-model="draft"
        type="text"
        class="tag-input"
        placeholder="tag name"
        :list="listId"
        @keyup.enter="applyEditor"
        @blur="applyEditor"
      />
      <datalist :id="listId">
        <option v-for="suggestion in suggestions" :key="suggestion" :value="suggestion" />
      </datalist>
    </template>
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
  color: inherit;
  font-size: 11px;
}

.tags-trigger {
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 12px;
}

.tag-input {
  padding: 4px 8px;
  font-size: 12px;
}
</style>
