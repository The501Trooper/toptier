import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import LeaderboardView from '../src/views/LeaderboardView.vue'

const board = {
  ranked: [
    { id: 1, title: 'Dune', media_type: 'movie', poster_url: null, elo_rating: 2450, match_count: 10, tier: 'S', tags: ['scifi'] },
    { id: 2, title: 'Arrival', media_type: 'movie', poster_url: null, elo_rating: 2000, match_count: 5, tier: 'B', tags: [] },
  ],
  not_experienced: [
    { id: 3, title: 'Foundation', media_type: 'tv', poster_url: null, elo_rating: 1500, match_count: 0, tier: 'D', tags: [] },
  ],
}

function jsonResponse(body) {
  return {
    ok: true,
    status: 200,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => body,
  }
}

describe('LeaderboardView', () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(board))
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('defaults to tier-row view with the not-interacted-with row collapsed', async () => {
    const wrapper = mount(LeaderboardView)
    await flushPromises()
    expect(wrapper.findComponent({ name: 'LeaderboardTierRow' }).exists()).toBe(true)
    expect(wrapper.findComponent({ name: 'LeaderboardListRow' }).exists()).toBe(false)
    expect(wrapper.findAllComponents({ name: 'LeaderboardTierRow' })).toHaveLength(2)
  })

  it('expands the not-interacted-with row on toggle click, in tier view only', async () => {
    const wrapper = mount(LeaderboardView)
    await flushPromises()
    await wrapper.find('.not-experienced-toggle').trigger('click')
    const rows = wrapper.findAllComponents({ name: 'LeaderboardTierRow' })
    expect(rows).toHaveLength(3)
    expect(rows[2].props('danger')).toBe(true)
  })

  it('switches to list view and renders LeaderboardListRow instead, with no not-interacted-with row', async () => {
    const wrapper = mount(LeaderboardView)
    await flushPromises()
    await wrapper.find('.not-experienced-toggle').trigger('click')
    await wrapper.find('.view-toggle button[value="list"]').trigger('click')
    expect(wrapper.findComponent({ name: 'LeaderboardTierRow' }).exists()).toBe(false)
    expect(wrapper.findAllComponents({ name: 'LeaderboardListRow' })).toHaveLength(2)
    expect(wrapper.find('.not-experienced-toggle').exists()).toBe(false)
  })
})
