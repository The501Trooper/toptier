import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import ImportView from '../src/views/ImportView.vue'

const collectionsList = [{ id: 1, name: 'Movies', media_type: 'movie', item_count: 3 }]

function jsonResponse(body) {
  return {
    ok: true,
    status: 200,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => body,
  }
}

const stubs = { RouterLink: { template: '<a><slot /></a>', props: ['to'] } }

function baseFetch(overrides = {}) {
  return vi.fn((url) => {
    const target = String(url)
    if (target.includes('/integrations/plex/connection')) {
      return Promise.resolve(jsonResponse({ connected: false, server_url: null }))
    }
    if (target.includes('/integrations/steam/connection')) {
      return Promise.resolve(jsonResponse({ connected: false, steam_id: null, profile_input: null }))
    }
    for (const [fragment, body] of Object.entries(overrides)) {
      if (target.includes(fragment)) return Promise.resolve(jsonResponse(body))
    }
    if (target.includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
    return Promise.resolve(jsonResponse({}))
  })
}

const RESULTS = [
  {
    title: 'Inception',
    year: 2010,
    summary: 'A thief who steals corporate secrets.',
    poster_url: 'http://img/inception.jpg',
    tags: [],
    media_type: 'movie',
    already_in_collection: false,
  },
  {
    title: 'Interstellar',
    year: 2014,
    summary: null,
    poster_url: null,
    tags: [],
    media_type: 'movie',
    already_in_collection: true,
  },
]

async function mountAndSearch(wrapperResults = RESULTS) {
  global.fetch = baseFetch()
  const wrapper = mount(ImportView, { global: { plugins: [createPinia()], stubs } })
  await flushPromises()

  global.fetch = baseFetch({ '/search': wrapperResults })
  await wrapper.find('.search-input').setValue('inception')
  await wrapper.find('.search-form').trigger('submit.prevent')
  await flushPromises()
  return wrapper
}

describe('ImportView — search and add', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => vi.restoreAllMocks())

  it('searches the catalogue for the selected collection', async () => {
    const wrapper = await mountAndSearch()

    const call = global.fetch.mock.calls.find(([url]) => String(url).includes('/search'))
    expect(call[0]).toContain('collection_id=1')
    expect(call[0]).toContain('q=inception')
    expect(wrapper.findAll('.search-result')).toHaveLength(2)
  })

  it('shows the year so similarly named titles can be told apart', async () => {
    const wrapper = await mountAndSearch()
    expect(wrapper.findAll('.search-result')[0].text()).toContain('2010')
  })

  it('adds a chosen result to the collection with its metadata', async () => {
    const wrapper = await mountAndSearch()

    global.fetch = baseFetch({ '/media': { id: 42 } })
    await wrapper.findAll('.search-result')[0].find('button').trigger('click')
    await flushPromises()

    const call = global.fetch.mock.calls.find(([url]) => String(url).includes('/media'))
    expect(JSON.parse(call[1].body)).toMatchObject({
      title: 'Inception',
      media_type: 'movie',
      collection_id: 1,
      poster_url: 'http://img/inception.jpg',
      summary: 'A thief who steals corporate secrets.',
    })
  })

  it('marks a title already in the collection instead of offering to add it twice', async () => {
    const wrapper = await mountAndSearch()
    const second = wrapper.findAll('.search-result')[1]

    // POST /api/media does not dedupe, so adding again would make a second row.
    expect(second.text()).toContain('Added')
    expect(second.find('button').exists()).toBe(false)
  })

  it('says when nothing matched rather than showing an empty panel', async () => {
    const wrapper = await mountAndSearch([])
    expect(wrapper.text()).toContain('No matches')
  })

  it('surfaces a missing provider key as the reason for no results', async () => {
    global.fetch = baseFetch()
    const wrapper = mount(ImportView, { global: { plugins: [createPinia()], stubs } })
    await flushPromises()

    global.fetch = vi.fn((url) => {
      if (String(url).includes('/search')) {
        return Promise.resolve({
          ok: false,
          status: 400,
          headers: new Map([['content-type', 'application/json']]),
          json: async () => ({ detail: 'Searching TMDB needs an API key. Set TMDB_API_KEY on the server' }),
        })
      }
      return Promise.resolve(jsonResponse(collectionsList))
    })
    await wrapper.find('.search-input').setValue('inception')
    await wrapper.find('.search-form').trigger('submit.prevent')
    await flushPromises()

    expect(wrapper.text()).toContain('TMDB_API_KEY')
  })
})
