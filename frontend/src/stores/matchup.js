import { defineStore } from 'pinia'

import { get, post } from '../api/client'
import { useCollectionsStore } from './collections'

export const useMatchupStore = defineStore('matchup', {
  state: () => ({
    items: [],
    tagFilter: null,
    error: '',
  }),
  actions: {
    async loadMatchup() {
      const collections = useCollectionsStore()
      if (!collections.selectedId) {
        this.items = []
        return
      }
      this.error = ''
      const params = new URLSearchParams({ collection_id: collections.selectedId })
      if (this.tagFilter) params.set('tag', this.tagFilter)
      try {
        const result = await get(`/matchup?${params.toString()}`)
        this.items = result.items
      } catch (err) {
        this.items = []
        this.error = err.body?.detail || 'Could not load a matchup. Broaden your filters or import more items.'
      }
    },
    async submitWinner(winnerId, loserId) {
      const collections = useCollectionsStore()
      await post(`/matchup/result?collection_id=${collections.selectedId}`, {
        result: 'winner',
        winner_id: winnerId,
        loser_id: loserId,
      })
      await this.loadMatchup()
    },
    async submitNotExperienced(itemId) {
      const collections = useCollectionsStore()
      await post(`/matchup/result?collection_id=${collections.selectedId}`, {
        result: 'not_experienced',
        item_id: itemId,
      })
      await this.loadMatchup()
    },
    setTag(value) {
      this.tagFilter = value || null
    },
  },
})
