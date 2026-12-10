<script setup>
import { computed, onMounted, ref } from 'vue'

import { post } from '../api/client'
import * as plexApi from '../api/plex'
import * as searchApi from '../api/search'
import * as steamApi from '../api/steam'
import CollectionPicker from '../components/CollectionPicker.vue'
import { useCollectionsStore } from '../stores/collections'
import { titleWithYear } from '../composables/titleWithYear'
import UiButton from '../ui/UiButton.vue'
import UiCard from '../ui/UiCard.vue'
import UiInput from '../ui/UiInput.vue'

const collections = useCollectionsStore()

// Each connector only serves certain media types, and the API silently links
// nothing when an item's type differs from its collection's. Showing a source
// that cannot work here is how an import ends up reporting success while
// adding nothing.
const SOURCE_MEDIA_TYPES = {
  plex: ['movie', 'tv'],
  steam: ['game'],
  trakt: ['movie', 'tv'],
}

const libraryType = computed(() => collections.selected?.media_type || null)

function servesLibrary(source) {
  return libraryType.value !== null && SOURCE_MEDIA_TYPES[source].includes(libraryType.value)
}

const CATALOGUE_NAMES = { movie: 'TMDB', tv: 'TMDB', game: 'RAWG', book: 'Open Library' }

const searchPlaceholder = computed(() =>
  libraryType.value
    ? `Search ${CATALOGUE_NAMES[libraryType.value] || 'the catalogue'} for a title to add`
    : 'Select a collection first',
)

const showPlex = computed(() => servesLibrary('plex'))
const showSteam = computed(() => servesLibrary('steam'))
const availableConnectors = computed(() => CONNECTORS.filter((c) => servesLibrary(c.name)))

const searchQuery = ref('')
const searchResults = ref([])
const searchStatus = ref('')
const searchBusy = ref(false)
const searched = ref(false)
const addedTitles = ref(new Set())

async function runSearch() {
  if (!collections.selectedId || !searchQuery.value.trim()) return
  searchBusy.value = true
  searchStatus.value = ''
  try {
    searchResults.value = await searchApi.searchTitles(collections.selectedId, searchQuery.value.trim())
    searched.value = true
  } catch (err) {
    searchResults.value = []
    searched.value = false
    // A missing provider key reads as "no such film" unless we say otherwise.
    searchStatus.value = err.body?.detail || 'Could not search right now.'
  } finally {
    searchBusy.value = false
  }
}

function isAdded(result) {
  return result.already_in_collection || addedTitles.value.has(titleWithYear(result))
}

async function addResult(result) {
  if (isAdded(result)) return
  try {
    await post('/media', {
      title: result.title,
      year: result.year ?? null,
      media_type: result.media_type,
      collection_id: collections.selectedId,
      tags: result.tags || [],
      poster_url: result.poster_url || null,
      summary: result.summary || null,
    })
    addedTitles.value = new Set([...addedTitles.value, titleWithYear(result)])
  } catch (err) {
    searchStatus.value = err.body?.detail || `Could not add "${result.title}".`
  }
}

const connectorStatus = ref('')
const fileStatus = ref('')
const manualStatus = ref('')

// Steam has its own card above. Trakt remains an unimplemented stub.
const CONNECTORS = [{ name: 'trakt', label: 'Trakt', soon: true }]

const steamConnected = ref(false)
const steamProfile = ref('')
const steamForm = ref({ profile: '', api_key: '' })
const steamMinPlaytime = ref(0)
const steamEnrich = ref(false)
const steamSkipUnplayed = ref(false)
const steamStatus = ref('')
const steamBusy = ref(false)

async function loadSteamConnection() {
  const { connected, profile_input } = await steamApi.getConnection()
  steamConnected.value = connected
  steamProfile.value = profile_input || ''
}

async function connectSteam() {
  steamBusy.value = true
  steamStatus.value = 'Checking that profile...'
  try {
    const { profile_input } = await steamApi.connect(steamForm.value.profile, steamForm.value.api_key)
    steamConnected.value = true
    steamProfile.value = profile_input || steamForm.value.profile
    steamForm.value = { profile: '', api_key: '' }
    steamStatus.value = ''
  } catch (err) {
    steamStatus.value = err.body?.detail || 'Could not connect to that Steam profile.'
  } finally {
    steamBusy.value = false
  }
}

async function disconnectSteam() {
  steamBusy.value = true
  try {
    await steamApi.disconnect()
    steamConnected.value = false
    steamProfile.value = ''
    steamStatus.value = ''
  } catch (err) {
    steamStatus.value = err.body?.detail || 'Failed to disconnect.'
  } finally {
    steamBusy.value = false
  }
}

async function importSteamLibrary() {
  if (!collections.selectedId) return
  steamBusy.value = true
  steamStatus.value = 'Reading your Steam library...'
  try {
    const items = await steamApi.importLibrary(
      collections.selectedId,
      Number(steamMinPlaytime.value) || 0,
      steamEnrich.value,
      steamSkipUnplayed.value,
    )
    steamStatus.value = `Imported ${items.length} games from Steam.`
  } catch (err) {
    steamStatus.value = err.body?.detail || 'Failed to import from Steam.'
  } finally {
    steamBusy.value = false
  }
}

const plexConnected = ref(false)
const plexServerUrl = ref('')
const plexForm = ref({ server_url: '', token: '' })
const plexSections = ref([])
const plexSelectedKeys = ref([])
const plexSkipUnwatched = ref(false)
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
    const items = await plexApi.importSections(
      plexSelectedKeys.value,
      collections.selectedId,
      plexSkipUnwatched.value,
    )
    plexStatus.value = `Imported ${items.length} items from Plex.`
  } catch (err) {
    plexStatus.value = err.body?.detail || 'Failed to import from Plex.'
  } finally {
    plexBusy.value = false
  }
}

// Reports what came back; titles are listed only while the list stays short
// enough to read in a status line.
function describeSync(unskipped, verb) {
  if (unskipped.length === 0) return `Nothing new ${verb} since the last sync.`
  const names = unskipped.length <= 5 ? `: ${unskipped.join(', ')}` : ''
  const count = unskipped.length === 1 ? '1 title' : `${unskipped.length} titles`
  return `${count} ${verb} since, now back in the rankings${names}.`
}

async function syncPlexWatched() {
  plexBusy.value = true
  plexStatus.value = 'Checking what you have watched on Plex...'
  try {
    const { unskipped } = await plexApi.syncWatched()
    plexStatus.value = describeSync(unskipped, 'watched')
  } catch (err) {
    plexStatus.value = err.body?.detail || 'Failed to sync from Plex.'
  } finally {
    plexBusy.value = false
  }
}

async function syncSteamPlayed() {
  steamBusy.value = true
  steamStatus.value = 'Checking what you have played on Steam...'
  try {
    const { unskipped } = await steamApi.syncPlayed()
    steamStatus.value = describeSync(unskipped, 'played')
  } catch (err) {
    steamStatus.value = err.body?.detail || 'Failed to sync from Steam.'
  } finally {
    steamBusy.value = false
  }
}

onMounted(async () => {
  if (!collections.loaded) await collections.load()
  await loadPlexConnection()
  await loadSteamConnection()
})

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

// form.fieldName only resolves because a named control shadows the form's own
// properties, which is fragile (a field named `action`, `submit` or `title`
// collides with a real HTMLFormElement member) and unsupported outside a
// browser. elements.namedItem is the explicit lookup and behaves the same.
function field(form, name) {
  return form.elements.namedItem(name)
}

async function uploadFile(event) {
  const form = event.target
  const file = field(form, 'file').files[0]
  if (!file || !collections.selectedId) return
  const body = new FormData()
  body.append('file', file)
  body.append('collection_id', collections.selectedId)
  // TXT rows carry no type of their own, and an item whose type differs from
  // its collection links to nothing, so the library's type is the only useful
  // default there is.
  if (libraryType.value) {
    body.append('default_media_type', libraryType.value)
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
  const title = field(form, 'title').value
  const tags = field(form, 'tags')
    .value.split(',')
    .map((t) => t.trim())
    .filter(Boolean)
  try {
    await post('/media', {
      title,
      // Forced to the collection's type: the API rejects anything else, so
      // offering a choice could only ever produce an error.
      media_type: libraryType.value,
      collection_id: collections.selectedId,
      tags,
      year: Number(field(form, 'year').value) || null,
      poster_url: field(form, 'poster_url').value || null,
      summary: field(form, 'summary').value || null,
    })
    manualStatus.value = `Added "${title}".`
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

    <UiCard title="Target collection">
      <CollectionPicker show-media-type />
      <p class="subcopy">All imports below add items to this collection. Create more in <router-link :to="{ name: 'collections' }">Collections</router-link>.</p>
    </UiCard>

    <UiCard title="Search and add">
      <form class="search-form" @submit.prevent="runSearch">
        <UiInput v-model="searchQuery" class="search-input" type="text" :placeholder="searchPlaceholder" />
        <UiButton type="submit" variant="primary" :disabled="searchBusy || !searchQuery.trim()">Search</UiButton>
      </form>

      <ul v-if="searchResults.length" class="search-results">
        <li v-for="result in searchResults" :key="`${result.title}-${result.year}`" class="search-result">
          <img v-if="result.poster_url" :src="result.poster_url" :alt="result.title" class="search-poster" />
          <div v-else class="search-poster search-poster-placeholder">{{ result.media_type }}</div>
          <div class="search-info">
            <span class="search-title">{{ result.title }}</span>
            <span v-if="result.year" class="search-year">{{ result.year }}</span>
            <p v-if="result.summary" class="search-summary">{{ result.summary }}</p>
          </div>
          <span v-if="isAdded(result)" class="search-added">Added</span>
          <UiButton v-else size="sm" variant="primary" @click="addResult(result)">Add</UiButton>
        </li>
      </ul>

      <p v-else-if="searched && !searchBusy" class="status">No matches for that title.</p>
      <p v-if="searchStatus" class="status">{{ searchStatus }}</p>
    </UiCard>

    <UiCard>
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
        <p v-if="libraryType" class="accepted-types">
          Rows without a type are treated as <strong>{{ libraryType }}</strong>
        </p>
        <button type="submit" class="hidden-submit">Upload</button>
      </form>
      <p v-if="fileStatus" class="status">{{ fileStatus }}</p>
    </UiCard>

    <UiCard v-if="showPlex" title="Plex">
      <form v-if="!plexConnected" class="plex-connect-form" @submit.prevent="connectPlex">
        <input v-model="plexForm.server_url" type="text" placeholder="Server URL (e.g. http://192.168.1.5:32400)" required />
        <input v-model="plexForm.token" type="text" placeholder="X-Plex-Token" required />
        <UiButton type="submit" variant="primary" :disabled="plexBusy">Connect</UiButton>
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
        <label class="status-option">
          <input v-model="plexSkipUnwatched" type="checkbox" class="plex-skip-unwatched" />
          Skip titles I haven't watched (a show counts once any episode is watched)
        </label>
        <div class="plex-actions">
          <UiButton variant="primary" class="plex-import-button" :disabled="plexBusy || !plexSelectedKeys.length" @click="importPlexSections">
            Import selected
          </UiButton>
          <UiButton variant="ghost" :disabled="plexBusy" @click="disconnectPlex">Disconnect</UiButton>
        </div>
        <div class="sync-row">
          <UiButton class="plex-sync-button" :disabled="plexBusy" @click="syncPlexWatched">Sync watched</UiButton>
          <span class="sync-hint">
            Brings back skipped movies and shows you've since watched on Plex, in all your collections. Never skips
            anything.
          </span>
        </div>
      </div>

      <p v-if="plexStatus" class="status">{{ plexStatus }}</p>
    </UiCard>

    <UiCard v-if="showSteam" title="Steam">
      <form v-if="!steamConnected" class="steam-connect-form" @submit.prevent="connectSteam">
        <input
          v-model="steamForm.profile"
          type="text"
          placeholder="Profile name or URL (e.g. example_user)"
          required
        />
        <input
          v-model="steamForm.api_key"
          type="text"
          placeholder="Steam API key (optional — uses the server's if blank)"
        />
        <UiButton type="submit" variant="primary" :disabled="steamBusy">Connect</UiButton>
      </form>

      <div v-else class="steam-connected">
        <p class="steam-profile">Connected to <code>{{ steamProfile }}</code></p>
        <label class="steam-option">
          Minimum playtime (minutes)
          <input v-model="steamMinPlaytime" type="number" min="0" step="10" />
        </label>
        <label class="steam-option checkbox">
          <input v-model="steamEnrich" type="checkbox" />
          Also fetch summaries (slower — one lookup per game)
        </label>
        <label class="status-option">
          <input v-model="steamSkipUnplayed" type="checkbox" class="steam-skip-unplayed" />
          Skip games I haven't played
        </label>
        <div class="steam-actions">
          <UiButton
            variant="primary"
            class="steam-import-button"
            :disabled="steamBusy || !collections.selectedId"
            @click="importSteamLibrary"
          >
            Import library
          </UiButton>
          <UiButton variant="ghost" :disabled="steamBusy" @click="disconnectSteam">Disconnect</UiButton>
        </div>
        <div class="sync-row">
          <UiButton class="steam-sync-button" :disabled="steamBusy" @click="syncSteamPlayed">Sync played</UiButton>
          <span class="sync-hint">
            Brings back skipped games you've since played on Steam, in all your collections. Never skips anything.
          </span>
        </div>
      </div>

      <p v-if="steamStatus" class="status">{{ steamStatus }}</p>
    </UiCard>

    <UiCard v-if="availableConnectors.length" title="Connect a source">
      <div class="connectors">
        <div v-for="connector in availableConnectors" :key="connector.name" class="connector-card">
          <span class="connector-logo" />
          <span class="connector-name">{{ connector.label }}</span>
          <span v-if="connector.soon" class="soon-badge">soon</span>
          <UiButton v-else variant="ghost" @click="runConnector(connector.name)">
            Connect
          </UiButton>
        </div>
      </div>
      <p v-if="connectorStatus" class="status">{{ connectorStatus }}</p>
    </UiCard>

    <UiCard title="Add manually">
      <form @submit.prevent="addManually">
        <input name="title" type="text" placeholder="Title" required />
        <input name="tags" type="text" placeholder="Tags (comma-separated)" />
        <input name="year" type="number" min="1800" max="2200" placeholder="Year (optional)" />
        <input name="poster_url" type="text" placeholder="Poster URL (optional)" />
        <input name="summary" type="text" placeholder="Summary (optional)" />
        <UiButton type="submit" variant="primary">Add</UiButton>
      </form>
      <p v-if="manualStatus" class="status">{{ manualStatus }}</p>
    </UiCard>
  </div>
</template>

<style scoped>
.search-form {
  display: flex;
  /* The view's generic `form` rule stacks fields, which is right for the
     manual-add form and wrong for a search box and its button. */
  flex-direction: row;
  gap: 10px;
}

.search-input {
  flex: 1;
}

.search-results {
  list-style: none;
  margin: 14px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 420px;
  overflow-y: auto;
}

.search-result {
  display: flex;
  align-items: center;
  gap: 12px;
}

.search-poster {
  flex: 0 0 auto;
  width: 40px;
  aspect-ratio: 2 / 3;
  object-fit: cover;
  border-radius: 6px;
  background: var(--bg-raised);
}

.search-poster-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: 9px;
  text-transform: uppercase;
}

.search-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.search-title {
  font-size: 13.5px;
  font-weight: 600;
}

.search-year {
  font-size: 11.5px;
  color: var(--text-faint);
  font-family: var(--font-mono);
}

.search-summary {
  margin: 0;
  font-size: 12px;
  color: var(--text-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.search-added {
  flex: 0 0 auto;
  font-size: 11.5px;
  color: var(--text-faint);
}

.steam-connect-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.steam-connected {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.steam-profile {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}

.steam-option {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text-muted);
}

.steam-option input[type='number'] {
  width: 90px;
}

.steam-option.checkbox {
  gap: 6px;
}

.status-option {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--text-muted);
}

.sync-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 4px;
}

.sync-hint {
  font-size: 12px;
  color: var(--text-faint);
}

.steam-actions {
  display: flex;
  gap: 8px;
}

.steam-import-button {
  flex: 1;
}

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

.plex-import-button {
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

form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.status {
  margin: 10px 0 0;
  font-size: 12.5px;
  color: var(--text-muted);
}
</style>
