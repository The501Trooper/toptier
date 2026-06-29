import { setActivePinia, createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { useMatchupStore } from '../src/stores/matchup'
import { useCollectionsStore } from '../src/stores/collections'

function jsonResponse(body) {
  return {
    ok: true,
    status: 200,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => body,
  }
}

describe('useMatchupStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('loadMatchup() does nothing and clears items when no collection is selected', async () => {
    global.fetch = vi.fn()
    const store = useMatchupStore()

    await store.loadMatchup()

    expect(store.items).toEqual([])
    expect(global.fetch).not.toHaveBeenCalled()
  })

  it('loadMatchup() includes collection_id from the collections store', async () => {
    const collections = useCollectionsStore()
    collections.selectedId = 7
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ items: [{ id: 1 }, { id: 2 }] }))
    const store = useMatchupStore()

    await store.loadMatchup()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('collection_id=7'),
      expect.anything(),
    )
    expect(store.items).toEqual([{ id: 1 }, { id: 2 }])
  })

  it('loadMatchup() includes the tag filter when set', async () => {
    const collections = useCollectionsStore()
    collections.selectedId = 7
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ items: [] }))
    const store = useMatchupStore()
    store.setTag('scifi')

    await store.loadMatchup()

    const [url] = global.fetch.mock.calls[0]
    expect(url).toContain('collection_id=7')
    expect(url).toContain('tag=scifi')
  })

  it('submitWinner() posts to /matchup/result with collection_id and then reloads', async () => {
    const collections = useCollectionsStore()
    collections.selectedId = 3
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ items: [] }))
    const store = useMatchupStore()

    await store.submitWinner(10, 20)

    const [url, options] = global.fetch.mock.calls[0]
    expect(url).toContain('/matchup/result')
    expect(url).toContain('collection_id=3')
    expect(JSON.parse(options.body)).toEqual({ result: 'winner', winner_id: 10, loser_id: 20 })
    // second call is the reload triggered by loadMatchup()
    expect(global.fetch.mock.calls[1][0]).toContain('/matchup?')
  })

  it('submitNotExperienced() posts to /matchup/result with collection_id and then reloads', async () => {
    const collections = useCollectionsStore()
    collections.selectedId = 3
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ items: [] }))
    const store = useMatchupStore()

    await store.submitNotExperienced(42)

    const [url, options] = global.fetch.mock.calls[0]
    expect(url).toContain('/matchup/result')
    expect(url).toContain('collection_id=3')
    expect(JSON.parse(options.body)).toEqual({ result: 'not_experienced', item_id: 42 })
  })
})
