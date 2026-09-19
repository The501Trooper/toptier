import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import MatchupView from '../src/views/MatchupView.vue'

const collectionsList = [{ id: 1, name: 'Movies', media_type: 'movie', item_count: 3 }]

const matchup = {
  collection_id: 1,
  tag_filter: null,
  items: [
    { id: 1, title: 'Dune', media_type: 'movie', poster_url: null, summary: 'Sand.', tags: ['scifi'] },
    { id: 2, title: 'Arrival', media_type: 'movie', poster_url: null, summary: 'Squid.', tags: [] },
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

const stubs = { RouterLink: { template: '<a><slot /></a>', props: ['to'] } }

function mountView() {
  return mount(MatchupView, { global: { plugins: [createPinia()], stubs } })
}

describe('MatchupView', () => {
  beforeEach(() => {
    global.fetch = vi.fn((url) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      return Promise.resolve(jsonResponse(matchup))
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('renders both cards of the pair', async () => {
    const wrapper = mountView()
    await flushPromises()

    const cards = wrapper.findAllComponents({ name: 'MatchupCard' })
    expect(cards).toHaveLength(2)
    expect(wrapper.text()).toContain('Dune')
    expect(wrapper.text()).toContain('Arrival')
  })

  it('shows a next step instead of a blank screen when there are no collections', async () => {
    global.fetch = vi.fn(() => Promise.resolve(jsonResponse([])))
    const wrapper = mountView()
    await flushPromises()

    // A brand-new account has no collections. The store returned early with an
    // empty error string, so the template rendered an empty region: no items,
    // no message, nothing to click.
    expect(wrapper.findComponent({ name: 'NoCollectionsNotice' }).exists()).toBe(true)
    expect(wrapper.findAllComponents({ name: 'MatchupCard' })).toHaveLength(0)
  })

  it('submits the winner when a card is chosen', async () => {
    const wrapper = mountView()
    await flushPromises()

    wrapper.findAllComponents({ name: 'MatchupCard' })[0].vm.$emit('pick', 1)
    await flushPromises()

    const post = global.fetch.mock.calls.find(
      ([, options]) => options?.method === 'POST' && String(options.body).includes('winner'),
    )
    expect(post).toBeTruthy()
    expect(JSON.parse(post[1].body)).toMatchObject({ result: 'winner', winner_id: 1, loser_id: 2 })
  })
})
