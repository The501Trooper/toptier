import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { reactive } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import NavRail from '../src/components/NavRail.vue'
import { useAuthStore } from '../src/stores/auth'
import { useCollectionsStore } from '../src/stores/collections'

const push = vi.fn()
let currentRoute

vi.mock('vue-router', () => ({
  useRouter: () => ({ push }),
  useRoute: () => currentRoute,
}))

const stubs = {
  RouterLink: { template: '<a :href="typeof to === \'string\' ? to : to.name"><slot /></a>', props: ['to'] },
}

// One pinia, set active AND handed to the component, so the stores the test
// manipulates are the same instances the component reads.
function mountRail() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(NavRail, { global: { plugins: [pinia], stubs } })
}

function openExportMenu(wrapper) {
  return wrapper.find('.export-trigger').trigger('click')
}

describe('NavRail', () => {
  beforeEach(() => {
    push.mockClear()
    // Reactive, because the component watches route.fullPath to close its menu.
    currentRoute = reactive({ fullPath: '/leaderboard' })
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      headers: new Map([['content-type', 'text/markdown']]),
      text: async () => '| Rank |\n',
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('scopes export links to the selected collection', async () => {
    const wrapper = mountRail()
    const collections = useCollectionsStore()
    collections.items = [{ id: 4, name: 'Movies', media_type: 'movie', item_count: 1 }]
    collections.selectedId = 4
    await wrapper.vm.$nextTick()

    await openExportMenu(wrapper)

    // The export endpoint requires collection_id; omitting it is a 422, which
    // is exactly how these links were broken before.
    const links = wrapper.findAll('a[download]')
    expect(links).toHaveLength(2)
    expect(links[0].attributes('href')).toBe('/api/export?format=markdown&collection_id=4')
    expect(links[1].attributes('href')).toBe('/api/export?format=json&collection_id=4')
  })

  it('offers no export links until a collection is selected', async () => {
    const wrapper = mountRail()
    await openExportMenu(wrapper)

    expect(wrapper.findAll('a[download]')).toHaveLength(0)
    expect(wrapper.text()).toContain('Select a collection first.')
  })

  it('closes the export menu when the route changes', async () => {
    const wrapper = mountRail()
    const collections = useCollectionsStore()
    collections.items = [{ id: 1, name: 'Movies', media_type: 'movie', item_count: 1 }]
    collections.selectedId = 1
    await openExportMenu(wrapper)
    expect(wrapper.find('.export-dropdown').exists()).toBe(true)

    currentRoute.fullPath = '/collections'
    await flushPromises()

    // Otherwise the menu follows the user onto the next screen.
    expect(wrapper.find('.export-dropdown').exists()).toBe(false)
  })

  it('shows the signed-in username', async () => {
    const wrapper = mountRail()
    const auth = useAuthStore()
    auth.user = { username: 'tester' }
    await wrapper.vm.$nextTick()

    expect(wrapper.find('.username').text()).toBe('tester')
  })

  it('logs out and returns to the login screen', async () => {
    const wrapper = mountRail()
    const auth = useAuthStore()
    auth.user = { username: 'tester' }
    await wrapper.vm.$nextTick()

    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      headers: new Map([['content-type', 'application/json']]),
      json: async () => ({}),
    })
    const switchUser = wrapper.findAll('button').find((b) => b.text() === 'Switch user')
    await switchUser.trigger('click')
    await flushPromises()

    expect(auth.user).toBeNull()
    expect(push).toHaveBeenCalledWith({ name: 'login' })
  })
})
