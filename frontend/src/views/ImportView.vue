<script setup>
import { onMounted, ref } from 'vue'

import { post } from '../api/client'
import * as plexApi from '../api/plex'
import { useCollectionsStore } from '../stores/collections'

const collections = useCollectionsStore()

const connectorStatus = ref('')
const fileStatus = ref('')
const manualStatus = ref('')

const CONNECTORS = [
  { name: 'steam', label: 'Steam', soon: false },
  { name: 'trakt', label: 'Trakt', soon: true },
]

const plexConnected = ref(false)
const plexServerUrl = ref('')
const plexForm = ref({ server_url: '', token: '' })
const plexSections = ref([])
const plexSelectedKeys = ref([])
const plexStatus = ref('')
const plexBusy = ref(false)

async function loadPlexConnection() {
  const { connected, server_url } = await plexApi.getConnection()
  plexConnected.value = connected
  plexServerUrl.value = server_url || ''
  if (connected) {
    await loadPlexSections()
  }
}

async function loadPlexSections() {
  try {
    plexSections.value = await plexApi.getSections()
  } catch (err) {
    plexStatus.value = err.body?.detail || 'Failed to load Plex libraries.'
  }
}

async function connectPlex() {
  plexBusy.value = true
  plexStatus.value = 'Connecting...'
  try {
    await plexApi.connect(plexForm.value.server_url, plexForm.value.token)
    plexConnected.value = true
    plexServerUrl.value = plexForm.value.server_url
    plexForm.value = { server_url: '', token: '' }
    plexStatus.value = ''
    await loadPlexSections()
  } catch (err) {
    plexStatus.value = err.body?.detail || 'Failed to connect to Plex server.'
  } finally {
    plexBusy.value = false
  }
}

async function disconnectPlex() {
  plexBusy.value = true
  try {
    await plexApi.disconnect()
    plexConnected.value = false
    plexServerUrl.value = ''
    plexSections.value = []
    plexSelectedKeys.value = []
    plexStatus.value = ''
  } catch (err) {
    plexStatus.value = err.body?.detail || 'Failed to disconnect.'
  } finally {
    plexBusy.value = false
  }
}

async function importPlexSections() {
  if (!plexSelectedKeys.value.length || !collections.selectedId) return
  plexBusy.value = true
  plexStatus.value = 'Importing from Plex...'
  try {
    const items = await plexApi.importSections(plexSelectedKeys.value, collections.selectedId)
    plexStatus.value = `Imported ${items.length} items from Plex.`
  } catch (err) {
    plexStatus.value = err.body?.detail || 'Failed to import from Plex.'
  } finally {
    plexBusy.value = false
  }
}

onMounted(async () => {
  if (!collections.loaded) await collections.load()
  await loadPlexConnection()
})

function selectCollection(id) {
  collections.select(Number(id))
}

async function runConnector(name) {
  if (!collections.selectedId) return
  connectorStatus.value = `Importing from ${name}...`
  try {
    const items = await post(`/ingest/${name}`, { collection_id: collections.selectedId })
    connectorStatus.value = `Imported ${items.length} items from ${name}.`
  } catch (err) {
    connectorStatus.value = err.body?.detail || `Failed to import from ${name}.`
  }
}

async function uploadFile(event) {
  const form = event.target
  const file = form.file.files[0]
  if (!file || !collections.selectedId) return
  const body = new FormData()
  body.append('file', file)
  body.append('collection_id', collections.selectedId)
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
  if (!collections.selectedId) return
  const tags = form.tags.value
    .split(',')
    .map((t) => t.trim())
    .filter(Boolean)
  try {
    await post('/media', {
      title: form.title.value,
      media_type: form.media_type.value,
      collection_id: collections.selectedId,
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
      <h3>Target collection</h3>
      <select :value="collections.selectedId" @change="selectCollection($event.target.value)">
        <option v-for="c in collections.items" :key="c.id" :value="c.id">{{ c.name }} ({{ c.media_type }})</option>
      </select>
      <p class="subcopy">All imports below add items to this collection. Create more in <router-link :to="{ name: 'collections' }">Collections</router-link>.</p>
    </section>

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
      <h3>Plex</h3>

      <form v-if="!plexConnected" class="plex-connect-form" @submit.prevent="connectPlex">
        <input v-model="plexForm.server_url" type="text" placeholder="Server URL (e.g. http://192.168.1.5:32400)" required />
        <input v-model="plexForm.token" type="text" placeholder="X-Plex-Token" required />
        <button type="submit" class="primary" :disabled="plexBusy">Connect</button>
      </form>

      <div v-else class="plex-connected">
        <p class="plex-server">Connected to <code>{{ plexServerUrl }}</code></p>
        <div v-if="plexSections.length" class="plex-sections">
          <label v-for="section in plexSections" :key="section.key" class="plex-section">
            <input type="checkbox" :value="section.key" v-model="plexSelectedKeys" />
            {{ section.title }}
          </label>
        </div>
        <p v-else class="status">No movie/show libraries found on this server.</p>
        <div class="plex-actions">
          <button type="button" class="primary" :disabled="plexBusy || !plexSelectedKeys.length" @click="importPlexSections">
            Import selected
          </button>
          <button type="button" class="connect-button" :disabled="plexBusy" @click="disconnectPlex">Disconnect</button>
        </div>
      </div>

      <p v-if="plexStatus" class="status">{{ plexStatus }}</p>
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

.plex-connect-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.plex-server {
  font-size: 12.5px;
  color: var(--text-muted);
  margin: 0 0 10px;
}

.plex-sections {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 12px;
}

.plex-section {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.plex-actions {
  display: flex;
  gap: 10px;
}

.plex-actions .primary {
  flex: 1;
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
