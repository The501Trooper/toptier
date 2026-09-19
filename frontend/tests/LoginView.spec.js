import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import LoginView from '../src/views/LoginView.vue'

function jsonResponse(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => body,
  }
}

const push = vi.fn()
const stubs = { RouterLink: { template: '<a><slot /></a>', props: ['to'] } }

vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))

function mountView() {
  return mount(LoginView, { global: { plugins: [createPinia()], stubs } })
}

async function fillCredentials(wrapper) {
  await wrapper.find('input[type="text"]').setValue('tester')
  await wrapper.find('input[type="password"]').setValue('secret123')
}

describe('LoginView', () => {
  beforeEach(() => {
    push.mockClear()
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(200, { username: 'tester' }))
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('logs in and routes on to the matchup', async () => {
    const wrapper = mountView()
    await fillCredentials(wrapper)
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()

    const call = global.fetch.mock.calls.find(([url]) => String(url).includes('/auth/login'))
    expect(call).toBeTruthy()
    expect(JSON.parse(call[1].body)).toEqual({ username: 'tester', password: 'secret123' })
    expect(push).toHaveBeenCalledWith({ name: 'matchup' })
  })

  it('registers instead once the mode is switched', async () => {
    const wrapper = mountView()
    await wrapper.find('.mode-switch').trigger('click')
    expect(wrapper.find('h2').text()).toBe('Register')

    await fillCredentials(wrapper)
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()

    expect(global.fetch.mock.calls.some(([url]) => String(url).includes('/auth/register'))).toBe(true)
  })

  it('shows the API message when credentials are rejected', async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(401, { detail: 'Invalid credentials' }))
    const wrapper = mountView()

    await fillCredentials(wrapper)
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()

    expect(wrapper.find('.error').text()).toBe('Invalid credentials')
    // A failed login must not navigate away from the form.
    expect(push).not.toHaveBeenCalled()
  })

  it('clears a previous error when the next attempt starts', async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(401, { detail: 'Invalid credentials' }))
    const wrapper = mountView()
    await fillCredentials(wrapper)
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()
    expect(wrapper.find('.error').exists()).toBe(true)

    global.fetch = vi.fn().mockResolvedValue(jsonResponse(200, { username: 'tester' }))
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()

    expect(wrapper.find('.error').exists()).toBe(false)
  })

  it('falls back to a generic message when the API gives no detail', async () => {
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(500, {}))
    const wrapper = mountView()

    await fillCredentials(wrapper)
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()

    expect(wrapper.find('.error').text()).toBe('Something went wrong')
  })
})
