<script setup>
import { ref } from 'vue'

import { post } from '../api/client'

const connectorStatus = ref('')
const fileStatus = ref('')
const manualStatus = ref('')

const CONNECTORS = [
  { name: 'plex', label: 'Plex', soon: false },
  { name: 'steam', label: 'Steam', soon: false },
  { name: 'trakt', label: 'Trakt', soon: true },
]

async function runConnector(name) {
  connectorStatus.value = `Importing from ${name}...`
  try {
    const items = await post(`/ingest/${name}`)
    connectorStatus.value = `Imported ${items.length} items from ${name}.`
  } catch (err) {
    connectorStatus.value = err.body?.detail || `Failed to import from ${name}.`
  }
}

async function uploadFile(event) {
  const form = event.target
  const file = form.file.files[0]
  if (!file) return
  const body = new FormData()
  body.append('file', file)
  if (form.default_media_type.value) {
    body.append('default_media_type', form.default_media_type.value)
  }
  try {
    const result = await post('/ingest/file', body)
    fileStatus.value = `Imported ${result.imported.length} items, ${result.errors.length} errors.`
  } catch (err) {
    fileStatus.value = err.body?.detail || 'Failed to import file.'
  }
}

function onDrop(event) {
  const file = event.dataTransfer.files[0]
  if (!file) return
  const fileInput = document.querySelector('.dropzone input[name="file"]')
  fileInput.files = event.dataTransfer.files
  fileInput.form.requestSubmit()
}

async function addManually(event) {
  const form = event.target
  const tags = form.tags.value
    .split(',')
    .map((t) => t.trim())
    .filter(Boolean)
  try {
    await post('/media', {
      title: form.title.value,
      media_type: form.media_type.value,
      tags,
      poster_url: form.poster_url.value || null,
      summary: form.summary.value || null,
    })
    manualStatus.value = `Added "${form.title.value}".`
    form.reset()
  } catch (err) {
    manualStatus.value = err.body?.detail || 'Failed to add item.'
  }
}
</script>

<template>
  <div class="import-view">
    <header>
      <h2>Import titles</h2>
      <p class="subcopy">Bulk-add items from a file or connect an external source.</p>
    </header>

    <section class="card">
      <form class="dropzone" @submit.prevent="uploadFile" @dragover.prevent @drop.prevent="onDrop">
        <span class="upload-icon">↑</span>
        <p>
          Drop a file or
          <label class="browse">
            browse
            <input name="file" type="file" accept=".json,.yaml,.yml,.txt" required @change="$event.target.form.requestSubmit()" />
          </label>
        </p>
        <p class="accepted-types">.json · .yaml · .txt</p>
        <select name="default_media_type">
          <option value="">No default (TXT lines must include a type)</option>
          <option value="movie">Movie</option>
          <option value="tv">TV</option>
          <option value="game">Game</option>
          <option value="book">Book</option>
        </select>
        <button type="submit" class="hidden-submit">Upload</button>
      </form>
      <p v-if="fileStatus" class="status">{{ fileStatus }}</p>
    </section>

    <section class="card">
      <h3>Connect a source</h3>
      <div class="connectors">
        <div v-for="connector in CONNECTORS" :key="connector.name" class="connector-card">
          <span class="connector-logo" />
          <span class="connector-name">{{ connector.label }}</span>
          <span v-if="connector.soon" class="soon-badge">soon</span>
          <button v-else type="button" class="connect-button" @click="runConnector(connector.name)">
            Connect
          </button>
        </div>
      </div>
      <p v-if="connectorStatus" class="status">{{ connectorStatus }}</p>
    </section>

    <section class="card">
      <h3>Add manually</h3>
      <form @submit.prevent="addManually">
        <input name="title" type="text" placeholder="Title" required />
        <select name="media_type" required>
          <option value="movie">Movie</option>
          <option value="tv">TV</option>
          <option value="game">Game</option>
          <option value="book">Book</option>
        </select>
        <input name="tags" type="text" placeholder="Tags (comma-separated)" />
        <input name="poster_url" type="text" placeholder="Poster URL (optional)" />
        <input name="summary" type="text" placeholder="Summary (optional)" />
        <button type="submit" class="primary">Add</button>
      </form>
      <p v-if="manualStatus" class="status">{{ manualStatus }}</p>
    </section>
  </div>
</template>

<style scoped>
.import-view {
  padding: 24px;
  max-width: 720px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

header h2 {
  font-family: var(--font-display);
  margin: 0 0 4px;
}

.subcopy {
  color: var(--text-muted);
  font-size: 13px;
  margin: 0;
}

.card {
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card);
  padding: 18px;
}

.card h3 {
  font-family: var(--font-display);
  font-size: 14px;
  margin: 0 0 12px;
}

.dropzone {
  border: 1px dashed var(--border-button);
  border-radius: var(--radius-card);
  padding: 28px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.upload-icon {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: var(--bg-raised);
  display: flex;
  align-items: center;
  justify-content: center;
}

.browse {
  color: var(--accent-text);
  cursor: pointer;
  text-decoration: underline;
}

.browse input {
  display: none;
}

.accepted-types {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-faint);
  margin: 0;
}

.hidden-submit {
  display: none;
}

.connectors {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.connector-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  background: var(--bg-raised);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card);
  padding: 14px;
  flex: 1;
  min-width: 110px;
}

.connector-logo {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--bg-raised-2);
}

.connector-name {
  font-size: 13px;
}

.soon-badge {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--text-faint);
  background: var(--bg-raised-2);
  padding: 3px 8px;
  border-radius: 999px;
}

.connect-button {
  background: transparent;
  border: 1px solid var(--accent);
  color: var(--accent-text);
  border-radius: 7px;
  padding: 5px 12px;
  font-size: 12px;
  cursor: pointer;
}

form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

input,
select {
  background: var(--bg-input);
  border: 1px solid var(--border-button);
  color: var(--text-primary);
  border-radius: var(--radius-chip);
  padding: 8px 10px;
  font-size: 13px;
}

.primary {
  background: var(--accent);
  color: var(--text-on-accent);
  border: none;
  border-radius: 9px;
  padding: 9px 0;
  font-weight: 600;
  cursor: pointer;
}

.status {
  margin: 10px 0 0;
  font-size: 12.5px;
  color: var(--text-muted);
}
</style>
