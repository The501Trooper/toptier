<script setup>
import { onMounted, ref } from 'vue'

import BackupCard from '../components/BackupCard.vue'
import SubCollectionBuilder from '../components/SubCollectionBuilder.vue'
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
const confirmingDeleteId = ref(null)
// Restarting and merging both overwrite ratings, so like delete they take a
// second click: { id, kind } names the row and the action awaiting it.
const confirming = ref(null)
const buildingFromId = ref(null)
const addingToId = ref(null)
const error = ref('')
const notice = ref('')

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

// Deleting a collection destroys every rating in it and cannot be undone, so
// it takes two clicks. Kept inline rather than using window.confirm(), which
// blocks the page and cannot be driven by the browser tests.
function askToDelete(collection) {
  confirmingDeleteId.value = collection.id
}

const plural = (count, noun) => `${count} ${noun}${count === 1 ? '' : 's'}`

function parentOf(collection) {
  return collection.parent_id != null ? collections.byId(collection.parent_id) : null
}

function metaFor(collection) {
  const meta = `${collection.media_type} · ${collection.item_count} items`
  const parent = parentOf(collection)
  return parent ? `${meta} · from ${parent.name}` : meta
}

function isConfirming(collection, kind) {
  return confirming.value?.id === collection.id && confirming.value.kind === kind
}

function onTitlesAdded(collection, added) {
  addingToId.value = null
  notice.value = `Added ${plural(added, 'title')} to ${collection.name}.`
}

function onSubCreated(created) {
  buildingFromId.value = null
  notice.value = `Created ${created.name} with ${plural(created.item_count, 'title')}.`
}

async function restartRatings(collection) {
  error.value = ''
  try {
    const { reset } = await collections.resetRatings(collection.id)
    confirming.value = null
    notice.value = `Reset ${plural(reset, 'rating')} in ${collection.name}.`
  } catch (err) {
    error.value = err.body?.detail || 'Failed to restart the rankings.'
  }
}

async function mergeIntoParent(collection) {
  const parent = parentOf(collection)
  error.value = ''
  try {
    const { moved } = await collections.mergeIntoParent(collection.id)
    confirming.value = null
    notice.value =
      moved === 0
        ? `${parent.name} already matches ${collection.name}'s order.`
        : `Moved ${plural(moved, 'title')} in ${parent.name}. A few matchups there will settle them against their new neighbours.`
  } catch (err) {
    error.value = err.body?.detail || 'Failed to merge into the parent collection.'
  }
}

async function removeCollection(id) {
  error.value = ''
  try {
    await collections.remove(id)
    confirmingDeleteId.value = null
  } catch (err) {
    error.value = err.body?.detail || 'Failed to delete collection.'
  }
}
</script>

<template>
  <div class="collections-view">
    <header>
      <h2>Collections</h2>
      <p class="subcopy">
        Each collection ranks its items independently. A sub-collection ranks a group picked from another, and can
        merge its order back.
      </p>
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
        <li
          v-for="{ collection, depth } in collections.tree"
          :key="collection.id"
          class="collection-row"
          :class="{ 'is-sub': depth > 0 }"
          :style="{ '--depth': depth }"
        >
          <template v-if="renamingId === collection.id">
            <UiInput v-model="renameValue" type="text" @keyup.enter="confirmRename" />
            <UiButton size="sm" @click="confirmRename">Save</UiButton>
            <UiButton size="sm" variant="ghost" @click="renamingId = null">Cancel</UiButton>
          </template>
          <template v-else-if="confirmingDeleteId === collection.id">
            <span class="confirm-delete">Delete {{ collection.name }} and {{ collection.item_count }} ratings?</span>
            <UiButton size="sm" variant="danger" @click="removeCollection(collection.id)">Confirm delete</UiButton>
            <UiButton size="sm" variant="ghost" @click="confirmingDeleteId = null">Cancel</UiButton>
          </template>
          <template v-else-if="isConfirming(collection, 'restart')">
            <span class="confirm-delete">Reset all {{ collection.item_count }} ratings in {{ collection.name }}?</span>
            <UiButton size="sm" variant="danger" @click="restartRatings(collection)">Confirm restart</UiButton>
            <UiButton size="sm" variant="ghost" @click="confirming = null">Cancel</UiButton>
          </template>
          <template v-else-if="isConfirming(collection, 'merge')">
            <span class="confirm-merge">
              Reorder these titles in {{ parentOf(collection).name }} to match {{ collection.name }}?
            </span>
            <UiButton size="sm" variant="primary" @click="mergeIntoParent(collection)">Confirm merge</UiButton>
            <UiButton size="sm" variant="ghost" @click="confirming = null">Cancel</UiButton>
          </template>
          <template v-else>
            <span class="collection-name">{{ collection.name }}</span>
            <span class="collection-meta">{{ metaFor(collection) }}</span>
            <UiButton size="sm" @click="startRename(collection)">Rename</UiButton>
            <UiButton size="sm" @click="buildingFromId = collection.id">New sub-collection</UiButton>
            <template v-if="parentOf(collection)">
              <UiButton size="sm" @click="addingToId = collection.id">Add titles</UiButton>
              <UiButton size="sm" @click="confirming = { id: collection.id, kind: 'restart' }">
                Restart rankings
              </UiButton>
              <UiButton size="sm" variant="outline" @click="confirming = { id: collection.id, kind: 'merge' }">
                Merge into {{ parentOf(collection).name }}
              </UiButton>
            </template>
            <UiButton size="sm" variant="danger" @click="askToDelete(collection)">Delete</UiButton>
          </template>
          <SubCollectionBuilder
            v-if="buildingFromId === collection.id"
            :parent="collection"
            class="builder"
            @created="onSubCreated"
            @cancel="buildingFromId = null"
          />
          <SubCollectionBuilder
            v-if="addingToId === collection.id && parentOf(collection)"
            :parent="parentOf(collection)"
            :target="collection"
            class="builder"
            @added="(added) => onTitlesAdded(collection, added)"
            @cancel="addingToId = null"
          />
        </li>
      </ul>
      <p v-if="notice" class="notice">{{ notice }}</p>
    </UiCard>

    <BackupCard />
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
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  padding-left: calc(var(--depth, 0) * 20px);
}

.collection-row.is-sub .collection-name::before {
  content: '↳ ';
  color: var(--text-faint);
}

.builder {
  flex-basis: 100%;
}

.collection-name {
  font-weight: 600;
}

.collection-meta {
  color: var(--text-muted);
  flex: 1;
}

.confirm-delete {
  flex: 1;
  color: var(--danger-text);
  font-weight: 600;
}

.confirm-merge {
  flex: 1;
  font-weight: 600;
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
