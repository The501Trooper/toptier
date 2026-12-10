// frontend/tests/App.spec.js
import { mount } from '@vue/test-utils'
import { createRouter, createWebHashHistory } from 'vue-router'
import { createPinia } from 'pinia'
import { describe, expect, it } from 'vitest'

import App from '../src/App.vue'

describe('App', () => {
  it('renders the app root element', () => {
    const routes = [
      { path: '/login', name: 'login', component: { template: '<div>Login</div>' }, meta: { public: true } },
      { path: '/', name: 'matchup', component: { template: '<div>Matchup</div>' } },
      { path: '/leaderboard', name: 'leaderboard', component: { template: '<div>Leaderboard</div>' } },
      { path: '/import', name: 'import', component: { template: '<div>Import</div>' } },
      { path: '/collections', name: 'collections', component: { template: '<div>Collections</div>' } },
      { path: '/settings', name: 'settings', component: { template: '<div>Settings</div>' } },
    ]
    const router = createRouter({ history: createWebHashHistory(), routes })
    const wrapper = mount(App, {
      global: { plugins: [router, createPinia()] },
    })
    expect(wrapper.find('#app-root').exists()).toBe(true)
  })
})
