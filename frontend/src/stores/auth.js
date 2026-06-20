import { defineStore } from 'pinia'

import { get, post } from '../api/client'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null,
    loaded: false,
  }),
  actions: {
    async fetchCurrentUser() {
      try {
        this.user = await get('/auth/me')
      } catch {
        this.user = null
      } finally {
        this.loaded = true
      }
    },
    async login(username, password) {
      this.user = await post('/auth/login', { username, password })
    },
    async register(username, password) {
      await post('/auth/register', { username, password })
      await this.login(username, password)
    },
    async logout() {
      await post('/auth/logout')
      this.user = null
    },
  },
})
