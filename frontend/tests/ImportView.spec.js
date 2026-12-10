import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import ImportView from '../src/views/ImportView.vue'

// ImportView's submit handlers read their fields off the form element by name
// (form.title.value, form.file.files[0], ...) rather than through v-model.
// That is deliberate — see UI_CONVENTIONS.md — but it means a refactor can
// silently detach a field and no other test would notice.

const collectionsList = [{ id: 1, name: 'Movies', media_type: 'movie', item_count: 3 }]
const gamesList = [{ id: 1, name: 'Games', media_type: 'game', item_count: 3 }]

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
  return mount(ImportView, { global: { plugins: [createPinia()], stubs } })
}

function routeFetch(overrides = {}) {
  return vi.fn((url) => {
    const target = String(url)
    if (target.includes('/collections')) return Promise.resolve(jsonResponse(collectionsList))
    if (target.includes('/integrations/plex/connection')) {
      return Promise.resolve(jsonResponse({ connected: false, server_url: null }))
    }
    if (target.includes('/integrations/steam/connection')) {
      return Promise.resolve(jsonResponse({ connected: false, steam_id: null, profile_input: null }))
    }
    for (const [fragment, body] of Object.entries(overrides)) {
      if (target.includes(fragment)) return Promise.resolve(jsonResponse(body))
    }
    return Promise.resolve(jsonResponse({}))
  })
}

describe('ImportView', () => {
  beforeEach(() => {
    localStorage.clear()
    global.fetch = routeFetch()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('keeps every field its submit handlers read by name', async () => {
    const wrapper = mountView()
    await flushPromises()

    // If any of these stops being a native named control, manual-add or
    // file-upload breaks with no other failing test.
    // media_type and default_media_type are deliberately absent: both follow
    // the target collection, since an item whose type differs from its
    // collection is created but linked to nothing.
    for (const name of ['file', 'title', 'tags', 'poster_url', 'summary']) {
      expect(wrapper.find(`[name="${name}"]`).exists(), `missing field: ${name}`).toBe(true)
    }
  })

  it('adds a manual item with its tags split and trimmed', async () => {
    const wrapper = mountView()
    await flushPromises()

    global.fetch = routeFetch({ '/media': { id: 9 } })

    await wrapper.find('[name="title"]').setValue('Dune')
    await wrapper.find('[name="tags"]').setValue(' scifi , epic ,, ')
    const manualForm = wrapper.find('[name="title"]').element.form
    await wrapper.findAll('form').find((f) => f.element === manualForm).trigger('submit.prevent')
    await flushPromises()

    const call = global.fetch.mock.calls.find(([url]) => String(url).includes('/media'))
    expect(call).toBeTruthy()
    expect(JSON.parse(call[1].body)).toMatchObject({
      title: 'Dune',
      collection_id: 1,
      tags: ['scifi', 'epic'],
    })
  })

  it('sends optional manual fields as null rather than empty strings', async () => {
    const wrapper = mountView()
    await flushPromises()

    global.fetch = routeFetch({ '/media': { id: 9 } })

    await wrapper.find('[name="title"]').setValue('Dune')
    const manualForm = wrapper.find('[name="title"]').element.form
    await wrapper.findAll('form').find((f) => f.element === manualForm).trigger('submit.prevent')
    await flushPromises()

    const call = global.fetch.mock.calls.find(([url]) => String(url).includes('/media'))
    expect(JSON.parse(call[1].body)).toMatchObject({ poster_url: null, summary: null })
  })

  it('reports how many items a file import brought in', async () => {
    const wrapper = mountView()
    await flushPromises()

    global.fetch = routeFetch({ '/ingest/file': { imported: [1, 2, 3], errors: [] } })

    const fileInput = wrapper.find('[name="file"]')
    const file = new File(['[]'], 'list.json', { type: 'application/json' })
    Object.defineProperty(fileInput.element, 'files', { value: [file], configurable: true })

    await wrapper.findAll('form').find((f) => f.element === fileInput.element.form).trigger('submit.prevent')
    await flushPromises()

    expect(wrapper.text()).toContain('Imported 3 items, 0 errors.')
  })

  it('surfaces the API message when an import fails', async () => {
    const wrapper = mountView()
    await flushPromises()

    global.fetch = vi.fn((url) => {
      if (String(url).includes('/ingest/file')) {
        return Promise.resolve({
          ok: false,
          status: 400,
          headers: new Map([['content-type', 'application/json']]),
          json: async () => ({ detail: 'Unsupported file type' }),
        })
      }
      return Promise.resolve(jsonResponse(collectionsList))
    })

    const fileInput = wrapper.find('[name="file"]')
    const file = new File(['x'], 'list.doc')
    Object.defineProperty(fileInput.element, 'files', { value: [file], configurable: true })

    await wrapper.findAll('form').find((f) => f.element === fileInput.element.form).trigger('submit.prevent')
    await flushPromises()

    expect(wrapper.text()).toContain('Unsupported file type')
  })

  it('does not import a file when no collection is selected', async () => {
    global.fetch = vi.fn(() => Promise.resolve(jsonResponse([])))
    const wrapper = mountView()
    await flushPromises()

    const fileInput = wrapper.find('[name="file"]')
    const file = new File(['[]'], 'list.json')
    Object.defineProperty(fileInput.element, 'files', { value: [file], configurable: true })

    global.fetch = routeFetch({ '/ingest/file': { imported: [], errors: [] } })
    await wrapper.findAll('form').find((f) => f.element === fileInput.element.form).trigger('submit.prevent')
    await flushPromises()

    // Every ingest route requires a collection_id, so sending one without a
    // selection would just be a 422.
    expect(global.fetch.mock.calls.some(([url]) => String(url).includes('/ingest/file'))).toBe(false)
  })
})

describe('ImportView — Steam', () => {
  // Steam is a games-only source, so these mount against a games library.
  beforeEach(() => {
    localStorage.clear()
    global.fetch = vi.fn((url) => {
      const target = String(url)
      if (target.includes('/integrations/plex/connection')) {
        return Promise.resolve(jsonResponse({ connected: false, server_url: null }))
      }
      if (target.includes('/integrations/steam/connection')) {
        return Promise.resolve(jsonResponse({ connected: false, steam_id: null, profile_input: null }))
      }
      if (target.includes('/collections')) return Promise.resolve(jsonResponse(gamesList))
      return Promise.resolve(jsonResponse({}))
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  function connectedFetch(overrides = {}) {
    return vi.fn((url, options) => {
      const target = String(url)
      if (target.includes('/collections')) return Promise.resolve(jsonResponse(gamesList))
      if (target.includes('/integrations/plex/connection')) {
        return Promise.resolve(jsonResponse({ connected: false, server_url: null }))
      }
      if (target.includes('/integrations/steam/connection')) {
        return Promise.resolve(
          jsonResponse({ connected: true, steam_id: '765611981', profile_input: 'example_user' }),
        )
      }
      for (const [fragment, body] of Object.entries(overrides)) {
        if (target.includes(fragment)) return Promise.resolve(jsonResponse(body))
      }
      return Promise.resolve(jsonResponse({}))
    })
  }

  it('asks for a profile when no Steam account is connected', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('.steam-connect-form').exists()).toBe(true)
    expect(wrapper.find('.steam-connected').exists()).toBe(false)
  })

  it('sends the profile and treats a blank key as a fallback to the server key', async () => {
    const wrapper = mountView()
    await flushPromises()

    global.fetch = connectedFetch()
    await wrapper.find('.steam-connect-form input[type="text"]').setValue('example_user')
    await wrapper.find('.steam-connect-form').trigger('submit.prevent')
    await flushPromises()

    const call = global.fetch.mock.calls.find(
      ([url, options]) => String(url).includes('/integrations/steam/connection') && options?.method === 'POST',
    )
    expect(JSON.parse(call[1].body)).toEqual({ profile: 'example_user', api_key: null })
  })

  it('shows the connected profile and an import control', async () => {
    global.fetch = connectedFetch()
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('.steam-profile').text()).toContain('example_user')
    expect(wrapper.find('.steam-import-button').exists()).toBe(true)
  })

  it('imports with the chosen minimum playtime', async () => {
    global.fetch = connectedFetch()
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.steam-option input[type="number"]').setValue('30')
    global.fetch = connectedFetch({ '/ingest/steam': [{ id: 1 }, { id: 2 }] })
    await wrapper.find('.steam-import-button').trigger('click')
    await flushPromises()

    const call = global.fetch.mock.calls.find(([url]) => String(url).includes('/ingest/steam'))
    expect(JSON.parse(call[1].body)).toEqual({
      collection_id: 1,
      min_playtime_minutes: 30,
      enrich_summaries: false,
      skip_unplayed: false,
    })
    expect(wrapper.text()).toContain('Imported 2 games from Steam.')
  })

  it('can ask the import to skip unplayed games', async () => {
    global.fetch = connectedFetch()
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.steam-skip-unplayed').setValue(true)
    global.fetch = connectedFetch({ '/ingest/steam': [] })
    await wrapper.find('.steam-import-button').trigger('click')
    await flushPromises()

    const call = global.fetch.mock.calls.find(([url]) => String(url).includes('/ingest/steam'))
    expect(JSON.parse(call[1].body).skip_unplayed).toBe(true)
  })

  it('syncs played status and names the games brought back', async () => {
    global.fetch = connectedFetch()
    const wrapper = mountView()
    await flushPromises()

    global.fetch = connectedFetch({ '/ingest/steam/sync': { unskipped: ['Hades', 'Celeste'] } })
    await wrapper.find('.steam-sync-button').trigger('click')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/ingest/steam/sync'),
      expect.objectContaining({ method: 'POST' }),
    )
    expect(wrapper.text()).toContain('2 titles played since, now back in the rankings: Hades, Celeste.')
  })

  it('says so when a sync finds nothing new', async () => {
    global.fetch = connectedFetch()
    const wrapper = mountView()
    await flushPromises()

    global.fetch = connectedFetch({ '/ingest/steam/sync': { unskipped: [] } })
    await wrapper.find('.steam-sync-button').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Nothing new played since the last sync.')
  })

  it('surfaces the private-profile message rather than reporting zero games', async () => {
    global.fetch = connectedFetch()
    const wrapper = mountView()
    await flushPromises()

    global.fetch = vi.fn((url) => {
      if (String(url).includes('/ingest/steam')) {
        return Promise.resolve({
          ok: false,
          status: 400,
          headers: new Map([['content-type', 'application/json']]),
          json: async () => ({ detail: 'Set Game details to Public in Steam privacy settings' }),
        })
      }
      return Promise.resolve(jsonResponse(collectionsList))
    })
    await wrapper.find('.steam-import-button').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Set Game details to Public')
  })
})

describe('ImportView — sources shown per library type', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  function fetchForType(mediaType) {
    const list = [{ id: 1, name: 'Target', media_type: mediaType, item_count: 0 }]
    return vi.fn((url) => {
      const target = String(url)
      if (target.includes('/integrations/plex/connection')) {
        return Promise.resolve(jsonResponse({ connected: false, server_url: null }))
      }
      if (target.includes('/integrations/steam/connection')) {
        return Promise.resolve(jsonResponse({ connected: false, steam_id: null, profile_input: null }))
      }
      if (target.includes('/collections')) return Promise.resolve(jsonResponse(list))
      return Promise.resolve(jsonResponse({}))
    })
  }

  async function mountFor(mediaType) {
    global.fetch = fetchForType(mediaType)
    const wrapper = mountView()
    await flushPromises()
    return wrapper
  }

  function sources(wrapper) {
    return {
      plex: wrapper.text().includes('Plex'),
      steam: wrapper.text().includes('Steam'),
      trakt: wrapper.text().includes('Trakt'),
      file: wrapper.find('[name="file"]').exists(),
      manual: wrapper.find('[name="title"]').exists(),
    }
  }

  it('offers Plex and Trakt but not Steam for a movie library', async () => {
    const wrapper = await mountFor('movie')
    expect(sources(wrapper)).toEqual({ plex: true, steam: false, trakt: true, file: true, manual: true })
  })

  it('offers Plex and Trakt for a tv library', async () => {
    const wrapper = await mountFor('tv')
    expect(sources(wrapper)).toMatchObject({ plex: true, trakt: true, steam: false })
  })

  it('offers only Steam for a game library', async () => {
    // Plex serves movie and show sections only, so importing it into a games
    // collection creates items that link to nothing.
    const wrapper = await mountFor('game')
    expect(sources(wrapper)).toEqual({ plex: false, steam: true, trakt: false, file: true, manual: true })
  })

  it('offers no connectors at all for a book library', async () => {
    const wrapper = await mountFor('book')
    expect(sources(wrapper)).toEqual({ plex: false, steam: false, trakt: false, file: true, manual: true })
  })

  it('adds manually with the library type rather than a free choice', async () => {
    // The API rejects an item whose media_type differs from its collection, so
    // a four-option dropdown could only ever produce a 400 for three of them.
    const wrapper = await mountFor('game')
    expect(wrapper.find('[name="media_type"]').exists()).toBe(false)

    global.fetch = fetchForType('game')
    await wrapper.find('[name="title"]').setValue('Hades')
    const form = wrapper.find('[name="title"]').element.form
    await wrapper.findAll('form').find((f) => f.element === form).trigger('submit.prevent')
    await flushPromises()

    const call = global.fetch.mock.calls.find(([url]) => String(url).includes('/media'))
    expect(JSON.parse(call[1].body)).toMatchObject({ title: 'Hades', media_type: 'game', collection_id: 1 })
  })
})
