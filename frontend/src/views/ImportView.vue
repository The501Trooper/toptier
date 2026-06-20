<script setup>
import { ref } from 'vue'

import { post } from '../api/client'

const connectorStatus = ref('')
const fileStatus = ref('')
const manualStatus = ref('')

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
    <section>
      <h3>Connect</h3>
      <button type="button" @click="runConnector('plex')">Import from Plex</button>
      <button type="button" @click="runConnector('steam')">Import from Steam</button>
      <button type="button" @click="runConnector('trakt')">Import from Trakt</button>
      <p v-if="connectorStatus">{{ connectorStatus }}</p>
    </section>

    <section>
      <h3>Upload file</h3>
      <form @submit.prevent="uploadFile">
        <input name="file" type="file" accept=".json,.yaml,.yml,.txt" required />
        <select name="default_media_type">
          <option value="">No default (TXT lines must include a type)</option>
          <option value="movie">Movie</option>
          <option value="tv">TV</option>
          <option value="game">Game</option>
          <option value="book">Book</option>
        </select>
        <button type="submit">Upload</button>
      </form>
      <p v-if="fileStatus">{{ fileStatus }}</p>
    </section>

    <section>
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
        <button type="submit">Add</button>
      </form>
      <p v-if="manualStatus">{{ manualStatus }}</p>
    </section>
  </div>
</template>
