import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, describe, expect, it, vi } from 'vitest'

import BackupCard from '../src/components/BackupCard.vue'

function jsonResponse(body, status = 200) {
  return {
    ok: status < 400,
    status,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => body,
  }
}

function chooseFile(wrapper, file) {
  const input = wrapper.find('input[type="file"]')
  Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
  return input.trigger('change')
}

describe('BackupCard', () => {
  afterEach(() => vi.restoreAllMocks())

  it('links the download to the backup endpoint', () => {
    const wrapper = mount(BackupCard, { global: { plugins: [createPinia()] } })
    const link = wrapper.find('a')
    expect(link.attributes('href')).toBe('/api/backup')
    expect(link.attributes('download')).toBeDefined()
  })

  it('uploads the chosen file, then reloads collections and reports the counts', async () => {
    global.fetch = vi.fn(async (url) =>
      url.includes('/backup/restore') ? jsonResponse({ collections: 2, items: 1 }) : jsonResponse([]),
    )
    const wrapper = mount(BackupCard, { global: { plugins: [createPinia()] } })

    await chooseFile(wrapper, new File(['{}'], 'backup.json', { type: 'application/json' }))
    await flushPromises()

    const [url, options] = global.fetch.mock.calls[0]
    expect(url).toContain('/backup/restore')
    expect(options.body).toBeInstanceOf(FormData)
    expect(options.body.get('file').name).toBe('backup.json')
    expect(global.fetch).toHaveBeenCalledWith(expect.stringMatching(/\/collections$/), expect.anything())
    expect(wrapper.find('.notice').text()).toBe('Restored 2 collections with 1 rating.')
  })

  it("shows the server's reason when a file is rejected", async () => {
    global.fetch = vi.fn(async () => jsonResponse({ detail: 'This file is not a MediaRanker backup' }, 400))
    const wrapper = mount(BackupCard, { global: { plugins: [createPinia()] } })

    await chooseFile(wrapper, new File(['nope'], 'notes.json'))
    await flushPromises()

    expect(wrapper.find('.error').text()).toBe('This file is not a MediaRanker backup')
  })
})
