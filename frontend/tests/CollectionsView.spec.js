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

  function clickByText(row, text) {
    return row.findAll('button').find((b) => b.text() === text).trigger('click')
  }

  it('the first Delete click asks for confirmation instead of deleting', async () => {
    const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
    await flushPromises()

    global.fetch = vi.fn().mockResolvedValue(jsonResponse(null))

    const firstRow = wrapper.findAll('.collection-row')[0]
    await clickByText(firstRow, 'Delete')
    await flushPromises()

    expect(global.fetch).not.toHaveBeenCalled()
    expect(wrapper.findAll('.collection-row')).toHaveLength(2)
  })

  it('names the collection and its size in the confirmation', async () => {
    const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
    await flushPromises()

    await clickByText(wrapper.findAll('.collection-row')[0], 'Delete')

    // The item count is what makes the consequence legible.
    expect(wrapper.find('.confirm-delete').text()).toBe('Delete Movies and 3 ratings?')
  })

  it('confirming the second click deletes', async () => {
    const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
    await flushPromises()

    const firstRow = wrapper.findAll('.collection-row')[0]
    await clickByText(firstRow, 'Delete')

    global.fetch = vi.fn().mockResolvedValue(jsonResponse(null))
    await clickByText(wrapper.findAll('.collection-row')[0], 'Confirm delete')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/collections/1'),
      expect.objectContaining({ method: 'DELETE' }),
    )
    expect(wrapper.findAll('.collection-row')).toHaveLength(1)
  })

  it('cancelling the confirmation deletes nothing and restores the row', async () => {
    const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
    await flushPromises()

    await clickByText(wrapper.findAll('.collection-row')[0], 'Delete')

    global.fetch = vi.fn().mockResolvedValue(jsonResponse(null))
    await clickByText(wrapper.findAll('.collection-row')[0], 'Cancel')
    await flushPromises()

    expect(global.fetch).not.toHaveBeenCalled()
    expect(wrapper.find('.confirm-delete').exists()).toBe(false)
    expect(wrapper.findAll('.collection-row')).toHaveLength(2)
  })

  it('asking to delete a second collection cancels the first prompt', async () => {
    const wrapper = mount(CollectionsView, { global: { plugins: [createPinia()] } })
    await flushPromises()

    await clickByText(wrapper.findAll('.collection-row')[0], 'Delete')
    await clickByText(wrapper.findAll('.collection-row')[1], 'Delete')

    // Only one row may be armed at a time, so a stray click cannot leave an
    // unnoticed confirm sitting on a different collection.
    expect(wrapper.findAll('.confirm-delete')).toHaveLength(1)
    expect(wrapper.find('.confirm-delete').text()).toBe('Delete Games and 1 ratings?')
  })
})
