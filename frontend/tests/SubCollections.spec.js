import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import CollectionsView from '../src/views/CollectionsView.vue'

function jsonResponse(body) {
  return {
    ok: true,
    status: 200,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => body,
  }
}

const COLLECTIONS = [
  { id: 1, name: 'Movies', media_type: 'movie', item_count: 3, parent_id: null },
  { id: 2, name: 'Marvel', media_type: 'movie', item_count: 2, parent_id: 1 },
]

const entry = (id, title, tags = []) => ({
  id,
  title,
  media_type: 'movie',
  poster_url: null,
  elo_rating: 1500,
  match_count: 3,
  tier: 'B',
  tags,
})

const LEADERBOARD = {
  ranked: [entry(10, 'Iron Man', ['superhero']), entry(11, 'Heat', ['crime']), entry(12, 'Thor', ['superhero'])],
  not_experienced: [entry(13, 'Eternals', ['superhero'])],
}

// Answers each request by URL so the order components fetch in doesn't matter.
function routeFetch(overrides = {}) {
  global.fetch = vi.fn(async (url, options = {}) => {
    for (const [fragment, body] of Object.entries(overrides)) {
      if (url.includes(fragment)) return jsonResponse(typeof body === 'function' ? body(options) : body)
    }
    if (url.includes('/leaderboard')) return jsonResponse(LEADERBOARD)
    return jsonResponse(COLLECTIONS)
  })
}

const rowFor = (wrapper, name) =>
  wrapper.findAll('.collection-row').find((r) => r.find('.collection-name').exists() && r.find('.collection-name').text() === name)
const button = (scope, text) => scope.findAll('button').find((b) => b.text() === text)

async function mountView() {
  const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
  await flushPromises()
  return wrapper
}

describe('sub-collections', () => {
  beforeEach(() => routeFetch())
  afterEach(() => vi.restoreAllMocks())

  it('lists a sub-collection beneath its parent and names the parent', async () => {
    const wrapper = await mountView()

    const rows = wrapper.findAll('.collection-row')
    expect(rows[1].classes()).toContain('is-sub')
    expect(rows[1].find('.collection-meta').text()).toBe('movie · 2 items · from Movies')
  })

  it('offers restart and merge only on a sub-collection', async () => {
    const wrapper = await mountView()

    expect(button(rowFor(wrapper, 'Movies'), 'Restart rankings')).toBeUndefined()
    expect(button(rowFor(wrapper, 'Marvel'), 'Restart rankings')).toBeDefined()
    expect(button(rowFor(wrapper, 'Marvel'), 'Merge into Movies')).toBeDefined()
  })

  it('builds a sub-collection from the titles picked out of the parent', async () => {
    let sentBody = null
    const wrapper = await mountView()
    routeFetch({
      '/sub-collections': (options) => {
        sentBody = JSON.parse(options.body)
        return { id: 3, name: 'Heroes', media_type: 'movie', item_count: 3, parent_id: 1 }
      },
    })

    await button(rowFor(wrapper, 'Movies'), 'New sub-collection').trigger('click')
    await flushPromises()

    const builder = wrapper.find('.sub-builder')
    const [nameInput, filterInput] = builder.findAll('input')
    await nameInput.setValue('Heroes')
    // Filtering matches tags too, so one word gathers the whole group.
    await filterInput.setValue('superhero')
    expect(builder.findAll('.title-toggle .title').map((t) => t.text())).toEqual(['Iron Man', 'Thor', 'Eternals'])
    await button(builder, 'Select shown').trigger('click')
    await button(builder, 'Start fresh').trigger('click')
    await builder.trigger('submit')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/collections/1/sub-collections'),
      expect.objectContaining({ method: 'POST' }),
    )
    expect(sentBody).toEqual({ name: 'Heroes', media_item_ids: [10, 12, 13], fresh: true })
    expect(wrapper.find('.sub-builder').exists()).toBe(false)
    expect(rowFor(wrapper, 'Heroes')).toBeDefined()
  })

  it('merges only after a second click, then reports what moved', async () => {
    const wrapper = await mountView()
    routeFetch({ '/merge': { moved: 2 } })

    await button(rowFor(wrapper, 'Marvel'), 'Merge into Movies').trigger('click')
    expect(global.fetch).not.toHaveBeenCalled()

    await button(wrapper, 'Confirm merge').trigger('click')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/collections/2/merge'),
      expect.objectContaining({ method: 'POST' }),
    )
    expect(wrapper.find('.notice').text()).toContain('Moved 2 titles in Movies')
  })

  it('restarts rankings only after a second click', async () => {
    const wrapper = await mountView()
    routeFetch({ '/ratings/reset': { reset: 2 } })

    await button(rowFor(wrapper, 'Marvel'), 'Restart rankings').trigger('click')
    expect(global.fetch).not.toHaveBeenCalled()
    await button(wrapper, 'Confirm restart').trigger('click')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/collections/2/ratings/reset'),
      expect.objectContaining({ method: 'POST' }),
    )
    expect(wrapper.find('.notice').text()).toBe('Reset 2 ratings in Marvel.')
  })

  it("adds more of the parent's titles, leaving out the ones already there", async () => {
    let sentBody = null
    const wrapper = await mountView()
    routeFetch({
      '/collections/2/items': (options) => {
        sentBody = JSON.parse(options.body)
        return { added: 1, collection: { ...COLLECTIONS[1], item_count: 3 } }
      },
      // Marvel already holds Iron Man and Thor.
      'collection_id=2': { ranked: [LEADERBOARD.ranked[0], LEADERBOARD.ranked[2]], not_experienced: [] },
    })

    await button(rowFor(wrapper, 'Marvel'), 'Add titles').trigger('click')
    await flushPromises()

    const builder = wrapper.find('.sub-builder')
    expect(builder.findAll('.title-toggle .title').map((t) => t.text())).toEqual(['Heat', 'Eternals'])
    await builder.findAll('.title-toggle')[1].trigger('click')
    await builder.trigger('submit')
    await flushPromises()

    expect(sentBody).toEqual({ media_item_ids: [13] })
    expect(rowFor(wrapper, 'Marvel').find('.collection-meta').text()).toBe('movie · 3 items · from Movies')
    expect(wrapper.find('.notice').text()).toBe('Added 1 title to Marvel.')
  })
})
