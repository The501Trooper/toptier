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
})
