import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import LeaderboardView from '../src/views/LeaderboardView.vue'
import { useCollectionsStore } from '../src/stores/collections'

const board = {
  ranked: [
    { id: 1, title: 'Dune', media_type: 'movie', poster_url: null, elo_rating: 2450, match_count: 10, tier: 'S', tags: ['scifi'] },
    { id: 2, title: 'Arrival', media_type: 'movie', poster_url: null, elo_rating: 2000, match_count: 5, tier: 'B', tags: [] },
  ],
  not_experienced: [
    { id: 3, title: 'Foundation', media_type: 'tv', poster_url: null, elo_rating: 1500, match_count: 0, tier: 'D', tags: [] },
  ],
}

const collectionsList = [
  { id: 1, name: 'Movies', media_type: 'movie', item_count: 3 },
  { id: 2, name: 'Games', media_type: 'game', item_count: 1 },
]

function jsonResponse(body) {
  return {
    ok: true,
    status: 200,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => body,
  }
}

function mountWithPinia() {
  const pinia = createPinia()
  const wrapper = mount(LeaderboardView, { global: { plugins: [pinia] } })
  return wrapper
}

describe('LeaderboardView', () => {
  beforeEach(() => {
    global.fetch = vi.fn((url) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      return Promise.resolve(jsonResponse(board))
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('defaults to tier-row view with the not-interacted-with row collapsed', async () => {
    const wrapper = mountWithPinia()
    await flushPromises()
    expect(wrapper.findComponent({ name: 'LeaderboardTierRow' }).exists()).toBe(true)
    expect(wrapper.findComponent({ name: 'LeaderboardListRow' }).exists()).toBe(false)
    expect(wrapper.findAllComponents({ name: 'LeaderboardTierRow' })).toHaveLength(2)
  })

  it('expands the not-interacted-with row on toggle click, in tier view only', async () => {
    const wrapper = mountWithPinia()
    await flushPromises()
    await wrapper.find('.not-experienced-toggle').trigger('click')
    const rows = wrapper.findAllComponents({ name: 'LeaderboardTierRow' })
    expect(rows).toHaveLength(3)
    expect(rows[2].props('danger')).toBe(true)
  })

  it('switches to list view and renders LeaderboardListRow instead, with no not-interacted-with row', async () => {
    const wrapper = mountWithPinia()
    await flushPromises()
    await wrapper.find('.not-experienced-toggle').trigger('click')
    await wrapper.find('.view-toggle button[value="list"]').trigger('click')
    expect(wrapper.findComponent({ name: 'LeaderboardTierRow' }).exists()).toBe(false)
    expect(wrapper.findAllComponents({ name: 'LeaderboardListRow' })).toHaveLength(2)
    expect(wrapper.find('.not-experienced-toggle').exists()).toBe(false)
  })

  it('fetches the leaderboard scoped to the selected collection_id', async () => {
    mountWithPinia()
    await flushPromises()

    const leaderboardCall = global.fetch.mock.calls.find(([url]) => String(url).includes('/leaderboard'))
    expect(leaderboardCall).toBeTruthy()
    expect(leaderboardCall[0]).toContain('collection_id=1')
  })

  it('switching the collection selector reloads the leaderboard with the new collection_id', async () => {
    const wrapper = mountWithPinia()
    await flushPromises()
    global.fetch.mockClear()

    const select = wrapper.find('select')
    await select.setValue('2')
    await flushPromises()

    const leaderboardCall = global.fetch.mock.calls.find(([url]) => String(url).includes('/leaderboard'))
    expect(leaderboardCall).toBeTruthy()
    expect(leaderboardCall[0]).toContain('collection_id=2')
  })

  it('shows a next step instead of a blank screen when there are no collections', async () => {
    global.fetch = vi.fn(() => Promise.resolve(jsonResponse([])))
    const wrapper = mountWithPinia()
    await flushPromises()

    // A brand-new account has no collections; the old code returned early and
    // rendered nothing at all, leaving the user with no way forward.
    expect(wrapper.findComponent({ name: 'NoCollectionsNotice' }).exists()).toBe(true)
  })
})
