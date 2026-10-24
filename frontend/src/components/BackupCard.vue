<script setup>
import { ref } from 'vue'

import { post } from '../api/client'
import { useCollectionsStore } from '../stores/collections'
import UiButton from '../ui/UiButton.vue'
import UiCard from '../ui/UiCard.vue'
import UiInput from '../ui/UiInput.vue'

const collections = useCollectionsStore()
const fileInput = ref(null)
const restoring = ref(false)
const notice = ref('')
const error = ref('')

const plural = (count, noun) => `${count} ${noun}${count === 1 ? '' : 's'}`

async function restore(event) {
  const file = event.target.files?.[0]
  if (!file) return
  notice.value = ''
  error.value = ''
  restoring.value = true
  try {
    const body = new FormData()
    body.append('file', file)
    const result = await post('/backup/restore', body)
    await collections.load()
    notice.value = `Restored ${plural(result.collections, 'collection')} with ${plural(result.items, 'rating')}.`
  } catch (err) {
    error.value = err.body?.detail || 'Failed to restore the backup.'
  } finally {
    restoring.value = false
    // Cleared so picking the same file again still fires a change.
    event.target.value = ''
  }
}
</script>

<template>
  <UiCard title="Backup">
    <p class="subcopy">
      A backup holds all your collections, sub-collections and rankings. Restoring adds its collections next to
      yours and never overwrites anything; a name that's already taken gets "(restored)" on the end.
    </p>
    <div class="actions">
      <UiButton href="/api/backup" download variant="secondary">Download backup</UiButton>
      <UiButton :disabled="restoring" @click="fileInput?.$el.click()">
        {{ restoring ? 'Restoring…' : 'Restore from backup' }}
      </UiButton>
      <UiInput ref="fileInput" type="file" accept=".json,application/json" class="file-input" @change="restore" />
    </div>
    <p v-if="notice" class="notice">{{ notice }}</p>
    <p v-if="error" class="error">{{ error }}</p>
  </UiCard>
</template>

<style scoped>
.subcopy {
  color: var(--text-muted);
  font-size: 12.5px;
  margin: 0 0 12px;
}

.actions {
  display: flex;
  gap: 10px;
}

.file-input {
  display: none;
}

.notice {
  margin: 10px 0 0;
  color: var(--accent-text);
  font-size: 12.5px;
}

.error {
  margin: 10px 0 0;
  color: var(--danger-text);
  font-size: 12.5px;
}
</style>
