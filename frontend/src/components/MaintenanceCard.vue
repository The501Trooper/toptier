<script setup>
import { onMounted, ref } from 'vue'

import { get, post } from '../api/client'
import UiButton from '../ui/UiButton.vue'
import UiCard from '../ui/UiCard.vue'

const stats = ref(null)
const busy = ref(false)
const confirmingClear = ref(false)
const notice = ref('')
const error = ref('')

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`
}

const plural = (count, noun) => `${count} ${noun}${count === 1 ? '' : 's'}`

async function loadStats() {
  try {
    stats.value = await get('/maintenance/poster-cache')
  } catch (err) {
    error.value = err.body?.detail || 'Could not read the poster cache.'
  }
}

async function run(action, describe) {
  busy.value = true
  notice.value = ''
  error.value = ''
  try {
    const result = await post(`/maintenance/poster-cache/${action}`)
    notice.value = describe(result)
    await loadStats()
  } catch (err) {
    error.value = err.body?.detail || 'That did not work. Try again.'
  } finally {
    busy.value = false
    confirmingClear.value = false
  }
}

const prune = () =>
  run('prune', (r) =>
    r.removed === 0
      ? 'Nothing to remove: every cached poster is still in use.'
      : `Removed ${plural(r.removed, 'unused poster')}, freeing ${formatBytes(r.bytes_freed)}.`,
  )

const clear = () =>
  run('clear', (r) => `Removed ${plural(r.removed, 'poster')}, freeing ${formatBytes(r.bytes_freed)}.`)

onMounted(loadStats)
</script>

<template>
  <UiCard title="Poster cache">
    <p class="subcopy">
      Posters are downloaded once and kept on the server, so they load quickly and keep working if the source goes
      away. The cache is shared by everyone on this server.
    </p>
    <p class="usage">
      <template v-if="stats">
        {{ plural(stats.files, 'poster') }} · <strong>{{ formatBytes(stats.bytes) }}</strong>
      </template>
      <template v-else>Reading the cache…</template>
    </p>

    <div v-if="confirmingClear" class="actions">
      <span class="confirm">Remove every cached poster? Each is downloaded again the next time it's shown.</span>
      <UiButton size="sm" variant="danger" :disabled="busy" @click="clear">Confirm clear</UiButton>
      <UiButton size="sm" variant="ghost" @click="confirmingClear = false">Cancel</UiButton>
    </div>
    <div v-else class="actions">
      <UiButton :disabled="busy" @click="prune">Remove unused</UiButton>
      <UiButton variant="danger" :disabled="busy || stats?.files === 0" @click="confirmingClear = true">
        Clear all
      </UiButton>
    </div>
    <p class="hint">
      Remove unused deletes posters for titles that no longer exist or have a newer poster. Clear all empties the
      cache.
    </p>
    <p v-if="notice" class="notice">{{ notice }}</p>
    <p v-if="error" class="error">{{ error }}</p>
  </UiCard>
</template>

<style scoped>
.subcopy,
.hint {
  color: var(--text-muted);
  font-size: 12.5px;
  margin: 0 0 12px;
}

.hint {
  color: var(--text-faint);
  margin: 10px 0 0;
}

.usage {
  margin: 0 0 12px;
  font-size: 13px;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.confirm {
  flex: 1;
  color: var(--danger-text);
  font-weight: 600;
  font-size: 12.5px;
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
