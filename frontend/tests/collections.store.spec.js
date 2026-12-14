import { setActivePinia, createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { useCollectionsStore } from '../src/stores/collections'

function jsonResponse(body) {
  return {
    ok: true,
    status: 200,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => body,
  }
}

function makeCollectionsList() {
  return [
    { id: 1, name: 'Movies', media_type: 'movie', item_count: 3 },
    { id: 2, name: 'Games', media_type: 'game', item_count: 1 },
  ]
}

describe('useCollectionsStore', () => {
  let collectionsList

  beforeEach(() => {
    setActivePinia(createPinia())
    collectionsList = makeCollectionsList()
    // The store now persists the selection, so without this a test that
    // selects a collection leaks that choice into every test after it.
    localStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('load() populates items and defaults selectedId to the first item', async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
    const store = useCollectionsStore()

    await store.load()

    expect(store.items).toEqual(collectionsList)
    expect(store.selectedId).toBe(1)
    expect(store.loaded).toBe(true)
  })

  it('create() appends and selects the new collection', async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
    const store = useCollectionsStore()
    await store.load()

    const created = { id: 3, name: 'Books', media_type: 'book', item_count: 0 }
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(created))

    await store.create('Books', 'book')

    expect(store.items).toHaveLength(3)
    expect(store.items[2]).toEqual(created)
    expect(store.selectedId).toBe(3)
  })

  it('rename() updates the item in place', async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
    const store = useCollectionsStore()
    await store.load()

    const updated = { id: 2, name: 'Video Games', media_type: 'game', item_count: 1 }
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(updated))

    await store.rename(2, 'Video Games')

    expect(store.items.find((c) => c.id === 2)).toEqual(updated)
  })

  it('remove() removes the item and reselects', async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
    const store = useCollectionsStore()
    await store.load()
    expect(store.selectedId).toBe(1)

    global.fetch = vi.fn().mockResolvedValue(jsonResponse(null))

    await store.remove(1)

    expect(store.items).toHaveLength(1)
    expect(store.items[0].id).toBe(2)
    expect(store.selectedId).toBe(2)
  })

  it('remove() nulls out selectedId when no items remain', async () => {
    const single = [{ id: 5, name: 'Only', media_type: 'movie', item_count: 0 }]
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(single))
    const store = useCollectionsStore()
    await store.load()
    expect(store.selectedId).toBe(5)

    global.fetch = vi.fn().mockResolvedValue(jsonResponse(null))

    await store.remove(5)

    expect(store.items).toHaveLength(0)
    expect(store.selectedId).toBeNull()
  })

  it('select() normalizes a string id to a number', async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
    const store = useCollectionsStore()
    await store.load()

    store.select('2')

    expect(store.selectedId).toBe(2)
  })

  describe('selection persistence', () => {
    beforeEach(() => {
      localStorage.clear()
    })

    it('select() remembers the choice across a reload', async () => {
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
      const first = useCollectionsStore()
      await first.load()
      first.select(2)

      // A reload is a fresh store against the same browser storage.
      setActivePinia(createPinia())
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(makeCollectionsList()))
      const reloaded = useCollectionsStore()
      await reloaded.load()

      expect(reloaded.selectedId).toBe(2)
    })

    it('keeps a selection remembered before the rename, under the new key', async () => {
      localStorage.setItem('mediaranker.selectedCollectionId', '2')
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
      const store = useCollectionsStore()

      await store.load()

      expect(store.selectedId).toBe(2)
      expect(localStorage.getItem('toptier.selectedCollectionId')).toBe('2')
      expect(localStorage.getItem('mediaranker.selectedCollectionId')).toBeNull()
    })

    it('falls back to the first collection when the remembered one is gone', async () => {
      localStorage.setItem('toptier.selectedCollectionId', '99')
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
      const store = useCollectionsStore()

      await store.load()

      // A dangling id would scope every request to a collection that no
      // longer exists, which the API answers with a 404.
      expect(store.selectedId).toBe(1)
    })

    it('survives storage being unavailable', async () => {
      vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
        throw new Error('storage disabled')
      })
      vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
        throw new Error('storage disabled')
      })
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
      const store = useCollectionsStore()

      await store.load()
      store.select(2)

      expect(store.selectedId).toBe(2)
    })

    it('remembers a newly created collection, not the previous selection', async () => {
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
      const store = useCollectionsStore()
      await store.load()

      const created = { id: 7, name: 'Books', media_type: 'book', item_count: 0 }
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(created))
      await store.create('Books', 'book')

      expect(localStorage.getItem('toptier.selectedCollectionId')).toBe('7')
    })

    it('forgets a collection that gets deleted', async () => {
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
      const store = useCollectionsStore()
      await store.load()
      store.select(1)

      global.fetch = vi.fn().mockResolvedValue(jsonResponse(null))
      await store.remove(1)

      // Otherwise the next reload restores a selection pointing at a
      // collection the user just destroyed.
      expect(localStorage.getItem('toptier.selectedCollectionId')).toBe('2')
    })
  })

  describe('tag discovery', () => {
    it('loadTags() fetches the tags of the selected collection', async () => {
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
      const store = useCollectionsStore()
      await store.load()

      global.fetch = vi.fn().mockResolvedValue(jsonResponse(['crime', 'scifi']))
      await store.loadTags()

      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/collections/1/tags'),
        expect.anything(),
      )
      expect(store.tags).toEqual(['crime', 'scifi'])
    })

    it('loadTags() clears tags and makes no request without a selection', async () => {
      const store = useCollectionsStore()
      store.tags = ['stale']
      global.fetch = vi.fn()

      await store.loadTags()

      expect(global.fetch).not.toHaveBeenCalled()
      expect(store.tags).toEqual([])
    })

    it('loadTags() leaves the filter usable if the request fails', async () => {
      global.fetch = vi.fn().mockResolvedValue(jsonResponse(collectionsList))
      const store = useCollectionsStore()
      await store.load()

      global.fetch = vi.fn().mockRejectedValue(new Error('offline'))
      await store.loadTags()

      // Suggestions are a convenience; losing them must not break filtering.
      expect(store.tags).toEqual([])
    })
  })
})
