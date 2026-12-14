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
    localStorage.clear()
    global.fetch = vi.fn((url) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      return Promise.resolve(jsonResponse(board))
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('defaults to tier-row view, with the skipped items below the tiers', async () => {
    const wrapper = mountWithPinia()
    await flushPromises()
    expect(wrapper.findComponent({ name: 'LeaderboardTierRow' }).exists()).toBe(true)
    expect(wrapper.findComponent({ name: 'LeaderboardListRow' }).exists()).toBe(false)
    // Two Elo tiers; the skipped items are their own section rather than a
    // third tier row.
    expect(wrapper.findAllComponents({ name: 'LeaderboardTierRow' })).toHaveLength(2)
    expect(wrapper.find('.skipped-section').exists()).toBe(true)
  })

  it('shows a D tier row for titles rated below 1200', async () => {
    const withD = {
      ranked: [
        ...board.ranked,
        { id: 4, title: 'Cats', media_type: 'movie', poster_url: null, elo_rating: 1100, match_count: 9, tier: 'D', tags: [] },
      ],
      not_experienced: [],
    }
    global.fetch = vi.fn((url) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      return Promise.resolve(jsonResponse(withD))
    })
    const wrapper = mountWithPinia()
    await flushPromises()

    const letters = wrapper.findAllComponents({ name: 'LeaderboardTierRow' }).map((row) => row.props('tierLetter'))
    expect(letters).toEqual(['S', 'B', 'D'])
  })

  it('switches to list view and renders LeaderboardListRow instead, with no skipped tier', async () => {
    const wrapper = mountWithPinia()
    await flushPromises()
    await wrapper.find('.view-toggle button[value="list"]').trigger('click')
    expect(wrapper.findComponent({ name: 'LeaderboardTierRow' }).exists()).toBe(false)
    expect(wrapper.findAllComponents({ name: 'LeaderboardListRow' })).toHaveLength(2)
    // Skipped items have no rank, so they stay out of a rank-ordered list.
    expect(wrapper.find('.reset-not-experienced').exists()).toBe(false)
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

  it('shows the skipped items without needing to be expanded', async () => {
    const wrapper = mountWithPinia()
    await flushPromises()

    // These used to hide behind a collapsed toggle, so a pile of skipped
    // titles was easy to forget about entirely.
    const tiles = wrapper.findAllComponents({ name: 'SkippedTile' })
    expect(tiles).toHaveLength(1)
    expect(tiles[0].props('entry').id).toBe(3)
  })

  it('keeps each Put back button in the same tile as the title it restores', async () => {
    global.fetch = vi.fn((url, options) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      if (options?.method === 'PATCH') return Promise.resolve(jsonResponse({}))
      return Promise.resolve(jsonResponse(board))
    })
    const wrapper = mountWithPinia()
    await flushPromises()

    // A poster strip with a separate list of buttons underneath made it hard
    // to tell which button belonged to which poster.
    const tile = wrapper.find('.skipped-tile')
    expect(tile.text()).toContain('Foundation')
    await tile.find('.put-back').trigger('click')
    await flushPromises()

    const patch = global.fetch.mock.calls.find(([, options]) => options?.method === 'PATCH')
    expect(patch[0]).toContain('/media/3/stats')
    expect(JSON.parse(patch[1].body)).toEqual({ not_experienced: false })
  })

  it('names the section for the kind of media the collection holds', async () => {
    const wrapper = mountWithPinia()
    await flushPromises()

    // "Not interacted with" reads as jargon; a movie library should say so.
    expect(wrapper.find('.skipped-label').text()).toBe('Not watched')
  })

  it('puts every skipped item back with one reset', async () => {
    const wrapper = mountWithPinia()
    await flushPromises()

    // The reload after a reset must answer like the real endpoint: a mock that
    // returns {reset: n} for every call left ranked/not_experienced undefined
    // and crashed the render, which surfaced only as an unhandled error
    // alongside a passing test.
    global.fetch = vi.fn((url) => {
      const target = String(url)
      if (target.includes('/not-experienced/reset')) return Promise.resolve(jsonResponse({ reset: 1 }))
      if (target.includes('/leaderboard')) {
        return Promise.resolve(jsonResponse({ ranked: board.ranked, not_experienced: [] }))
      }
      return Promise.resolve(jsonResponse(collectionsList))
    })
    await wrapper.find('.reset-not-experienced').trigger('click')
    await flushPromises()

    const call = global.fetch.mock.calls.find(([url]) =>
      String(url).includes('/not-experienced/reset'),
    )
    expect(call).toBeTruthy()
    expect(call[1].method).toBe('POST')
    // The tier goes away once nothing is skipped.
    expect(wrapper.find('.skipped-section').exists()).toBe(false)
  })

  it('reports a failed leaderboard load instead of rendering nothing', async () => {
    global.fetch = vi.fn((url) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      return Promise.resolve({
        ok: false,
        status: 500,
        headers: new Map([['content-type', 'application/json']]),
        json: async () => ({ detail: 'Leaderboard unavailable' }),
      })
    })
    const wrapper = mountWithPinia()
    await flushPromises()

    expect(wrapper.find('.error').text()).toBe('Leaderboard unavailable')
  })

  it('survives a response missing its arrays rather than crashing the render', async () => {
    global.fetch = vi.fn((url) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      return Promise.resolve(jsonResponse({}))
    })
    const wrapper = mountWithPinia()
    await flushPromises()

    expect(wrapper.findAllComponents({ name: 'LeaderboardTierRow' })).toHaveLength(0)
    expect(wrapper.find('.skipped-section').exists()).toBe(false)
  })

  it('offers no reset when nothing has been skipped', async () => {
    global.fetch = vi.fn((url) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      return Promise.resolve(jsonResponse({ ranked: board.ranked, not_experienced: [] }))
    })
    const wrapper = mountWithPinia()
    await flushPromises()

    expect(wrapper.find('.reset-not-experienced').exists()).toBe(false)
  })
})


describe('LeaderboardView — moving titles by hand', () => {
  const moved = {
    ranked: [
      { ...board.ranked[1], elo_rating: 2460, tier: 'S', moved: true, algorithm_rating: 2000 },
      board.ranked[0],
    ],
    not_experienced: board.not_experienced,
  }

  beforeEach(() => {
    localStorage.clear()
    global.fetch = vi.fn((url) => {
      const target = String(url)
      if (target.includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      if (target.includes('/leaderboard/move')) return Promise.resolve(jsonResponse(moved))
      return Promise.resolve(jsonResponse(board))
    })
  })

  afterEach(() => vi.restoreAllMocks())

  async function listView() {
    const wrapper = mountWithPinia()
    await flushPromises()
    await wrapper.findAll('.segmented-control button').find((b) => b.text() === 'List').trigger('click')
    // jsdom has no layout: give row i the band from i*100 to i*100+80.
    wrapper.findAll('.list-row').forEach((row, i) => {
      row.element.getBoundingClientRect = () => ({ top: i * 100, height: 80, bottom: i * 100 + 80 })
    })
    return wrapper
  }

  const pointer = (type, clientY) => window.dispatchEvent(new MouseEvent(type, { clientY, bubbles: true }))

  async function drag(wrapper, rowIndex, fromY, toY, target = '.list-row', pointerType = 'mouse') {
    await wrapper.findAll(target)[rowIndex].trigger('pointerdown', { clientY: fromY, button: 0, pointerType })
    pointer('pointermove', toY)
    await wrapper.vm.$nextTick()
  }

  const moveCalls = () => global.fetch.mock.calls.filter(([url]) => String(url).includes('/leaderboard/move'))

  it('drags a title to a new place and shows it there with its algorithm score', async () => {
    const wrapper = await listView()

    await drag(wrapper, 1, 140, 20)
    expect(wrapper.findAll('.list-row')[1].classes()).toContain('dragging')
    expect(wrapper.findAll('.list-row')[0].classes()).toContain('drop-before')

    pointer('pointerup', 20)
    await flushPromises()

    expect(JSON.parse(moveCalls()[0][1].body)).toEqual({ collection_id: 1, tag: null, media_item_id: 2, position: 0 })
    const top = wrapper.findAll('.list-row')[0]
    expect(top.find('.title').text()).toContain('Arrival')
    expect(top.find('.moved-icon').exists()).toBe(true)
    expect(top.find('.elo').text()).toBe('2460')
    expect(top.find('.algorithm').text()).toBe('(2000)')
    expect(wrapper.find('.dragging').exists()).toBe(false)
  })

  it('marks the gap below the last row when dragging to the bottom', async () => {
    const wrapper = await listView()

    await drag(wrapper, 0, 20, 170)

    expect(wrapper.findAll('.list-row')[1].classes()).toContain('drop-after')
    pointer('pointerup', 170)
    await flushPromises()
    expect(JSON.parse(moveCalls()[0][1].body).position).toBe(1)
  })

  it('treats a press without movement as a click, not a drag', async () => {
    const wrapper = await listView()

    await drag(wrapper, 1, 140, 142)
    pointer('pointerup', 142)
    await flushPromises()

    expect(moveCalls()).toHaveLength(0)
  })

  it('does nothing when dropped back where it started', async () => {
    const wrapper = await listView()

    await drag(wrapper, 0, 20, 60)
    expect(wrapper.find('.drop-before').exists()).toBe(false)
    expect(wrapper.find('.drop-after').exists()).toBe(false)
    pointer('pointerup', 60)
    await flushPromises()

    expect(moveCalls()).toHaveLength(0)
  })

  it('cancels a drag on Escape', async () => {
    const wrapper = await listView()

    await drag(wrapper, 1, 140, 20)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    pointer('pointerup', 20)
    await flushPromises()

    expect(moveCalls()).toHaveLength(0)
  })

  it('needs the handle to start a touch drag, so swiping still scrolls', async () => {
    const wrapper = await listView()

    await drag(wrapper, 1, 140, 20, '.list-row', 'touch')
    pointer('pointerup', 20)
    await flushPromises()
    expect(moveCalls()).toHaveLength(0)

    await drag(wrapper, 1, 140, 20, '.drag-handle', 'touch')
    pointer('pointerup', 20)
    await flushPromises()
    expect(moveCalls()).toHaveLength(1)
  })

  it('moves one place with the arrow keys on the handle', async () => {
    const wrapper = await listView()

    await wrapper.findAll('.drag-handle')[1].trigger('keydown', { key: 'ArrowUp' })
    await flushPromises()

    expect(JSON.parse(moveCalls()[0][1].body).position).toBe(0)
  })

  it('offers Reset only on moved titles, and it undoes the move', async () => {
    const wrapper = await listView()
    expect(wrapper.find('.unpin').exists()).toBe(false)

    await drag(wrapper, 1, 140, 20)
    pointer('pointerup', 20)
    await flushPromises()

    const resets = wrapper.findAll('.unpin')
    expect(resets).toHaveLength(1)
    expect(resets[0].text()).toBe('Reset')

    await resets[0].trigger('click')
    await flushPromises()

    const call = global.fetch.mock.calls.find(([url]) => String(url).includes('/leaderboard/unpin'))
    expect(JSON.parse(call[1].body)).toEqual({ collection_id: 1, tag: null, media_item_id: 2 })
    expect(wrapper.find('.moved-icon').exists()).toBe(false)
    expect(wrapper.find('.unpin').exists()).toBe(false)
  })

  it('marks moved titles in the tier view too', async () => {
    global.fetch = vi.fn((url) =>
      Promise.resolve(jsonResponse(String(url).includes('/collections') ? collectionsList : moved)),
    )
    const wrapper = mountWithPinia()
    await flushPromises()

    expect(wrapper.findAll('.moved-badge')).toHaveLength(1)
  })
})
