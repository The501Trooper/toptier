import { defineStore } from 'pinia'

import { get, post } from '../api/client'

export const useMatchupStore = defineStore('matchup', {
  state: () => ({
    items: [],
    mediaTypeFilter: null,
    tagFilter: null,
    error: '',
  }),
  actions: {
    async loadMatchup() {
      this.error = ''
      const params = new URLSearchParams()
      if (this.mediaTypeFilter) params.set('media_type', this.mediaTypeFilter)
      if (this.tagFilter) params.set('tag', this.tagFilter)
      const query = params.toString() ? `?${params.toString()}` : ''
      try {
        const result = await get(`/matchup${query}`)
        this.items = result.items
      } catch (err) {
        this.items = []
        this.error = err.body?.detail || 'Could not load a matchup. Broaden your filters or import more items.'
      }
    },
    async submitWinner(winnerId, loserId) {
      await post('/matchup/result', { result: 'winner', winner_id: winnerId, loser_id: loserId })
      await this.loadMatchup()
    },
    async submitNotExperienced(itemId) {
      await post('/matchup/result', { result: 'not_experienced', item_id: itemId })
      await this.loadMatchup()
    },
    setFilters(mediaType, tag) {
      this.mediaTypeFilter = mediaType || null
      this.tagFilter = tag || null
    },
  },
})
