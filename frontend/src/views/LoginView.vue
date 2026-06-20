<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()

const mode = ref('login')
const username = ref('')
const password = ref('')
const error = ref('')

async function submit() {
  error.value = ''
  try {
    if (mode.value === 'login') {
      await auth.login(username.value, password.value)
    } else {
      await auth.register(username.value, password.value)
    }
    router.push({ name: 'matchup' })
  } catch (err) {
    error.value = err.body?.detail || 'Something went wrong'
  }
}
</script>

<template>
  <div class="login-view">
    <h2>{{ mode === 'login' ? 'Log in' : 'Register' }}</h2>
    <form @submit.prevent="submit">
      <label>
        Username
        <input v-model="username" type="text" required />
      </label>
      <label>
        Password
        <input v-model="password" type="password" required />
      </label>
      <p v-if="error" class="error">{{ error }}</p>
      <button type="submit">{{ mode === 'login' ? 'Log in' : 'Register' }}</button>
    </form>
    <button type="button" @click="mode = mode === 'login' ? 'register' : 'login'">
      {{ mode === 'login' ? 'Need an account? Register' : 'Have an account? Log in' }}
    </button>
  </div>
</template>
