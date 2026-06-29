import { defineStore } from 'pinia'

import * as collectionsApi from '../api/collections'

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
        this.selectedId = this.items[0].id
      }
    },
    select(id) {
      this.selectedId = Number(id)
    },
    async create(name, mediaType) {
      const created = await collectionsApi.create(name, mediaType)
      this.items.push(created)
      this.selectedId = created.id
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
      }
    },
  },
})
