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

function mountView(options = {}) {
  return mount(MatchupView, { global: { plugins: [createPinia()], stubs }, ...options })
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

  it('keeps undo disabled until there is a pick to take back', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('.undo-button').attributes('disabled')).toBeDefined()
  })

  it('undoes the last pick from the button', async () => {
    global.fetch = vi.fn((url) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      return Promise.resolve(jsonResponse({ ...matchup, can_undo: true }))
    })
    const wrapper = mountView()
    await flushPromises()

    const button = wrapper.find('.undo-button')
    expect(button.attributes('disabled')).toBeUndefined()
    await button.trigger('click')
    await flushPromises()

    expect(global.fetch.mock.calls.some(([url]) => String(url).includes('/matchup/undo'))).toBe(true)
    // The view listens on window; left mounted, it would answer the next
    // test's key presses too.
    wrapper.unmount()
  })

  it('undoes the last pick with the U key, but not while typing', async () => {
    global.fetch = vi.fn((url) => {
      if (String(url).includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
      return Promise.resolve(jsonResponse({ ...matchup, can_undo: true }))
    })
    const wrapper = mountView({ attachTo: document.body })
    await flushPromises()
    const undoCalls = () => global.fetch.mock.calls.filter(([url]) => String(url).includes('/matchup/undo'))

    const input = document.createElement('input')
    document.body.appendChild(input)
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'u', bubbles: true }))
    await flushPromises()
    expect(undoCalls()).toHaveLength(0)

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'u' }))
    await flushPromises()
    expect(undoCalls()).toHaveLength(1)

    input.remove()
    wrapper.unmount()
  })
})
