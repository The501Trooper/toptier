<script setup>
import { useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()

async function handleLogout() {
  await auth.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <nav class="nav-bar">
    <router-link :to="{ name: 'matchup' }">Matchup</router-link>
    <router-link :to="{ name: 'leaderboard' }">Leaderboard</router-link>
    <router-link :to="{ name: 'import' }">Import</router-link>
    <span class="nav-spacer" />
    <span v-if="auth.user">{{ auth.user.username }}</span>
    <button type="button" @click="handleLogout">Logout</button>
  </nav>
</template>
