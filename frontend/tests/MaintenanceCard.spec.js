import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import MaintenanceCard from '../src/components/MaintenanceCard.vue'

function jsonResponse(body) {
  return { ok: true, status: 200, headers: new Map([['content-type', 'application/json']]), json: async () => body }
}

function routeFetch(responses) {
  global.fetch = vi.fn(async (url) => {
    const match = Object.keys(responses).find((fragment) => url.endsWith(fragment))
    return jsonResponse(responses[match])
  })
}

const button = (wrapper, text) => wrapper.findAll('button').find((b) => b.text() === text)

describe('MaintenanceCard', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows how many posters are cached and how much space they take', async () => {
    routeFetch({ '/poster-cache': { files: 412, bytes: 38 * 1024 * 1024 } })
    const wrapper = mount(MaintenanceCard)
    await flushPromises()

    expect(wrapper.find('.usage').text()).toBe('412 posters · 38.0 MB')
  })

  it('removes unused posters and refreshes the totals', async () => {
    routeFetch({ '/poster-cache': { files: 3, bytes: 3000 } })
    const wrapper = mount(MaintenanceCard)
    await flushPromises()

    routeFetch({ '/poster-cache/prune': { removed: 2, bytes_freed: 2048 }, '/poster-cache': { files: 1, bytes: 952 } })
    await button(wrapper, 'Remove unused').trigger('click')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/maintenance/poster-cache/prune'),
      expect.objectContaining({ method: 'POST' }),
    )
    expect(wrapper.find('.notice').text()).toBe('Removed 2 unused posters, freeing 2.0 KB.')
    expect(wrapper.find('.usage').text()).toBe('1 poster · 952 B')
  })

  it('clears everything only after a second click', async () => {
    routeFetch({ '/poster-cache': { files: 3, bytes: 3000 } })
    const wrapper = mount(MaintenanceCard)
    await flushPromises()

    routeFetch({ '/poster-cache/clear': { removed: 3, bytes_freed: 3000 }, '/poster-cache': { files: 0, bytes: 0 } })
    await button(wrapper, 'Clear all').trigger('click')
    expect(global.fetch).not.toHaveBeenCalled()

    await button(wrapper, 'Confirm clear').trigger('click')
    await flushPromises()

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/maintenance/poster-cache/clear'),
      expect.objectContaining({ method: 'POST' }),
    )
    expect(wrapper.find('.notice').text()).toBe('Removed 3 posters, freeing 2.9 KB.')
  })
})
