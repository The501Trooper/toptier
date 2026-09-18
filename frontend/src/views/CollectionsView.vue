<script setup>
import { onMounted, ref } from 'vue'

import { useCollectionsStore } from '../stores/collections'

const collections = useCollectionsStore()
const newName = ref('')
const newMediaType = ref('movie')
const renamingId = ref(null)
const renameValue = ref('')
const error = ref('')

onMounted(() => collections.load())

async function createCollection() {
  if (!newName.value.trim()) return
  error.value = ''
  try {
    await collections.create(newName.value.trim(), newMediaType.value)
    newName.value = ''
  } catch (err) {
    error.value = err.body?.detail || 'Failed to create collection.'
  }
}

function startRename(collection) {
  renamingId.value = collection.id
  renameValue.value = collection.name
}

async function confirmRename() {
  if (!renameValue.value.trim()) return
  error.value = ''
  try {
    await collections.rename(renamingId.value, renameValue.value.trim())
    renamingId.value = null
  } catch (err) {
    error.value = err.body?.detail || 'Failed to rename collection.'
  }
}

async function removeCollection(id) {
  error.value = ''
  try {
    await collections.remove(id)
  } catch (err) {
    error.value = err.body?.detail || 'Failed to delete collection.'
  }
}
</script>

<template>
  <div class="collections-view">
    <header>
      <h2>Collections</h2>
      <p class="subcopy">Each collection ranks its items independently.</p>
    </header>

    <section class="card">
      <h3>Create a collection</h3>
      <form @submit.prevent="createCollection">
        <input v-model="newName" type="text" placeholder="Name (e.g. All Plex Movies)" required />
        <select v-model="newMediaType">
          <option value="movie">Movie</option>
          <option value="tv">TV</option>
          <option value="game">Game</option>
          <option value="book">Book</option>
        </select>
        <button type="submit" class="primary">Create</button>
      </form>
      <p v-if="error" class="error">{{ error }}</p>
    </section>

    <section class="card">
      <h3>Your collections</h3>
      <ul class="collection-list">
        <li v-for="collection in collections.items" :key="collection.id" class="collection-row">
          <template v-if="renamingId === collection.id">
            <input v-model="renameValue" type="text" @keyup.enter="confirmRename" />
            <button type="button" @click="confirmRename">Save</button>
            <button type="button" @click="renamingId = null">Cancel</button>
          </template>
          <template v-else>
            <span class="collection-name">{{ collection.name }}</span>
            <span class="collection-meta">{{ collection.media_type }} · {{ collection.item_count }} items</span>
            <button type="button" @click="startRename(collection)">Rename</button>
            <button type="button" @click="removeCollection(collection.id)">Delete</button>
          </template>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.collections-view {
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

form {
  display: flex;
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
  padding: 9px 14px;
  font-weight: 600;
  cursor: pointer;
}

.collection-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.collection-row {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
}

.collection-name {
  font-weight: 600;
}

.collection-meta {
  color: var(--text-muted);
  flex: 1;
}

.error {
  margin: 10px 0 0;
  color: var(--danger-text);
  font-size: 12.5px;
}
</style>
