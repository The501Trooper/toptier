<script setup>
import { onMounted, ref } from 'vue'

import { useCollectionsStore } from '../stores/collections'
import UiButton from '../ui/UiButton.vue'
import UiCard from '../ui/UiCard.vue'
import UiInput from '../ui/UiInput.vue'
import UiSelect from '../ui/UiSelect.vue'

const collections = useCollectionsStore()
const newName = ref('')
const newMediaType = ref('movie')
const renamingId = ref(null)
const renameValue = ref('')
const error = ref('')

const MEDIA_TYPES = [
  { value: 'movie', label: 'Movie' },
  { value: 'tv', label: 'TV' },
  { value: 'game', label: 'Game' },
  { value: 'book', label: 'Book' },
]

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

    <UiCard title="Create a collection">
      <form @submit.prevent="createCollection">
        <UiInput v-model="newName" type="text" placeholder="Name (e.g. All Plex Movies)" required />
        <UiSelect v-model="newMediaType" :options="MEDIA_TYPES" />
        <UiButton type="submit" variant="primary">Create</UiButton>
      </form>
      <p v-if="error" class="error">{{ error }}</p>
    </UiCard>

    <UiCard title="Your collections">
      <ul class="collection-list">
        <li v-for="collection in collections.items" :key="collection.id" class="collection-row">
          <template v-if="renamingId === collection.id">
            <UiInput v-model="renameValue" type="text" @keyup.enter="confirmRename" />
            <UiButton size="sm" @click="confirmRename">Save</UiButton>
            <UiButton size="sm" variant="ghost" @click="renamingId = null">Cancel</UiButton>
          </template>
          <template v-else>
            <span class="collection-name">{{ collection.name }}</span>
            <span class="collection-meta">{{ collection.media_type }} · {{ collection.item_count }} items</span>
            <UiButton size="sm" @click="startRename(collection)">Rename</UiButton>
            <UiButton size="sm" variant="danger" @click="removeCollection(collection.id)">Delete</UiButton>
          </template>
        </li>
      </ul>
    </UiCard>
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

form {
  display: flex;
  gap: 10px;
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
