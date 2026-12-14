import { defineStore } from 'pinia'

import * as collectionsApi from '../api/collections'

const SELECTED_KEY = 'toptier.selectedCollectionId'
// Where the selection was kept while the app was called MediaRanker.
const LEGACY_SELECTED_KEY = 'mediaranker.selectedCollectionId'

// Storage is absent in some embedded webviews and throws when site data is
// blocked, so every access is guarded — remembering the selection is a
// convenience and must never be able to break loading the app.
function readStoredSelection() {
  try {
    const storage = globalThis.localStorage
    let raw = storage?.getItem(SELECTED_KEY) ?? null
    if (raw === null) {
      raw = storage?.getItem(LEGACY_SELECTED_KEY) ?? null
      if (raw !== null) {
        storage.setItem(SELECTED_KEY, raw)
        storage.removeItem(LEGACY_SELECTED_KEY)
      }
    }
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

// Collections in display order: each sub-collection directly beneath its
// parent, with its nesting depth. A sub-collection whose parent is missing
// from the list is shown at the top level rather than dropped.
function orderAsTree(items) {
  const ids = new Set(items.map((c) => c.id))
  const children = new Map()
  for (const c of items) {
    const key = c.parent_id != null && ids.has(c.parent_id) ? c.parent_id : null
    if (!children.has(key)) children.set(key, [])
    children.get(key).push(c)
  }
  const ordered = []
  const visit = (parentId, depth) => {
    for (const c of children.get(parentId) || []) {
      ordered.push({ collection: c, depth })
      visit(c.id, depth + 1)
    }
  }
  visit(null, 0)
  return ordered
}

export const useCollectionsStore = defineStore('collections', {
  state: () => ({
    items: [],
    selectedId: null,
    tags: [],
    loaded: false,
  }),
  getters: {
    selected(state) {
      return state.items.find((c) => c.id === state.selectedId) || null
    },
    tree(state) {
      return orderAsTree(state.items)
    },
    byId(state) {
      return (id) => state.items.find((c) => c.id === id) || null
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
    // The tag filter is free text, so the UI needs to know which tags the
    // selected collection actually uses. Suggestions are a convenience: a
    // failure here must never stop the user typing a tag by hand.
    async loadTags() {
      if (!this.selectedId) {
        this.tags = []
        return
      }
      try {
        this.tags = await collectionsApi.tags(this.selectedId)
      } catch {
        this.tags = []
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
      // Sub-collections outlive their parent, detached from it.
      this.items = this.items
        .filter((c) => c.id !== id)
        .map((c) => (c.parent_id === id ? { ...c, parent_id: null } : c))
      if (this.selectedId === id) {
        this.selectedId = this.items[0]?.id ?? null
        writeStoredSelection(this.selectedId)
      }
    },
    async createSub(parentId, name, mediaItemIds, fresh) {
      const created = await collectionsApi.createSub(parentId, name, mediaItemIds, fresh)
      this.items.push(created)
      this.selectedId = created.id
      writeStoredSelection(this.selectedId)
      return created
    },
    async addToSub(id, mediaItemIds) {
      const { added, collection } = await collectionsApi.addToSub(id, mediaItemIds)
      const index = this.items.findIndex((c) => c.id === id)
      if (index !== -1) this.items[index] = collection
      return added
    },
    resetRatings(id) {
      return collectionsApi.resetRatings(id)
    },
    mergeIntoParent(id) {
      return collectionsApi.mergeIntoParent(id)
    },
  },
})
