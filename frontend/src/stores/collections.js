import { defineStore } from 'pinia'

import * as collectionsApi from '../api/collections'

const SELECTED_KEY = 'mediaranker.selectedCollectionId'

// Storage is absent in some embedded webviews and throws when site data is
// blocked, so every access is guarded — remembering the selection is a
// convenience and must never be able to break loading the app.
function readStoredSelection() {
  try {
    const raw = globalThis.localStorage?.getItem(SELECTED_KEY)
    const id = Number(raw)
    return raw !== null && Number.isFinite(id) ? id : null
  } catch {
    return null
  }
}

function writeStoredSelection(id) {
  try {
    if (id === null) globalThis.localStorage?.removeItem(SELECTED_KEY)
    else globalThis.localStorage?.setItem(SELECTED_KEY, String(id))
  } catch {
    // Ignored: the selection simply won't survive a reload.
  }
}

export const useCollectionsStore = defineStore('collections', {
  state: () => ({
    items: [],
    selectedId: null,
    loaded: false,
  }),
  getters: {
    selected(state) {
      return state.items.find((c) => c.id === state.selectedId) || null
    },
  },
  actions: {
    async load() {
      this.items = await collectionsApi.list()
      this.loaded = true
      if (this.selectedId === null && this.items.length > 0) {
        // A remembered id is only honoured if that collection still exists;
        // a dangling one would scope every request to a deleted collection,
        // which the API answers with a 404.
        const remembered = readStoredSelection()
        const exists = this.items.some((c) => c.id === remembered)
        this.selectedId = exists ? remembered : this.items[0].id
      }
    },
    select(id) {
      this.selectedId = Number(id)
      writeStoredSelection(this.selectedId)
    },
    async create(name, mediaType) {
      const created = await collectionsApi.create(name, mediaType)
      this.items.push(created)
      this.selectedId = created.id
      writeStoredSelection(this.selectedId)
      return created
    },
    async rename(id, name) {
      const updated = await collectionsApi.rename(id, name)
      const index = this.items.findIndex((c) => c.id === id)
      if (index !== -1) this.items[index] = updated
    },
    async remove(id) {
      await collectionsApi.remove(id)
      this.items = this.items.filter((c) => c.id !== id)
      if (this.selectedId === id) {
        this.selectedId = this.items[0]?.id ?? null
        writeStoredSelection(this.selectedId)
      }
    },
  },
})
