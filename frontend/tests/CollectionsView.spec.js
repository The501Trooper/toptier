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

function makeCollectionsList() {
  return [
    { id: 1, name: 'Movies', media_type: 'movie', item_count: 3 },
    { id: 2, name: 'Games', media_type: 'game', item_count: 1 },
  ]
}

describe('CollectionsView', () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(makeCollectionsList()))
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('renders the list of collections from the store', async () => {
    const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
    await flushPromises()

    const rows = wrapper.findAll('.collection-row')
    expect(rows).toHaveLength(2)
    expect(rows[0].find('.collection-name').text()).toBe('Movies')
    expect(rows[0].find('.collection-meta').text()).toBe('movie · 3 items')
    expect(rows[1].find('.collection-name').text()).toBe('Games')
  })

  it('submitting the create form calls store.create and clears the input', async () => {
    const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
    await flushPromises()

    const created = { id: 3, name: 'Books', media_type: 'movie', item_count: 0 }
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(created))

    const input = wrapper.find('input[type="text"]')
    await input.setValue('Books')
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/collections'),
      expect.objectContaining({ method: 'POST' }),
    )
    expect(input.element.value).toBe('')
    expect(wrapper.findAll('.collection-row')).toHaveLength(3)
  })

  it('clicking Rename then Save calls rename', async () => {
    const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
    await flushPromises()

    const updated = { id: 1, name: 'Renamed Movies', media_type: 'movie', item_count: 3 }
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(updated))

    const firstRow = wrapper.findAll('.collection-row')[0]
    await firstRow.find('button').trigger('click') // Rename button

    const renameInput = firstRow.find('input[type="text"]')
    await renameInput.setValue('Renamed Movies')
    const saveButton = firstRow.findAll('button').find((b) => b.text() === 'Save')
    await saveButton.trigger('click')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/collections/1'),
      expect.objectContaining({ method: 'PATCH' }),
    )
    expect(wrapper.findAll('.collection-row')[0].find('.collection-name').text()).toBe('Renamed Movies')
  })

  it('clicking Delete calls remove', async () => {
    const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
    await flushPromises()

    global.fetch = vi.fn().mockResolvedValue(jsonResponse(null))

    const firstRow = wrapper.findAll('.collection-row')[0]
    const deleteButton = firstRow.findAll('button').find((b) => b.text() === 'Delete')
    await deleteButton.trigger('click')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/collections/1'),
      expect.objectContaining({ method: 'DELETE' }),
    )
    expect(wrapper.findAll('.collection-row')).toHaveLength(1)
  })
})
