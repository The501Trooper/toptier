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
  <div class="login-page">
    <div class="login-card">
      <div class="brand">
        <span class="brand-mark" />
        <span class="brand-name">MediaRanker</span>
      </div>
      <p class="caption">self-hosted · no account needed</p>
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
        <button type="submit" class="primary">{{ mode === 'login' ? 'Log in' : 'Register' }}</button>
      </form>

      <button type="button" class="mode-switch" @click="mode = mode === 'login' ? 'register' : 'login'">
        {{ mode === 'login' ? 'Need an account? Register' : 'Have an account? Log in' }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-page);
}

.login-card {
  width: 100%;
  max-width: 470px;
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card-lg);
  padding: 46px 36px;
  box-shadow: 0 14px 40px rgba(0, 0, 0, 0.3);
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}

.brand-mark {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--accent);
}

.brand-name {
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 18px;
}

.caption {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-faint-2);
  margin: 8px 0 24px;
}

h2 {
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 17px;
  margin: 0 0 18px;
}

form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12.5px;
  color: var(--text-muted);
}

input {
  background: var(--bg-input);
  border: 1px solid var(--border-button);
  border-radius: var(--radius-chip);
  color: var(--text-primary);
  padding: 9px 11px;
  font-size: 14px;
}

.error {
  color: var(--danger-text);
  font-size: 12.5px;
  margin: 0;
}

.primary {
  background: var(--accent);
  color: var(--text-on-accent);
  border: none;
  border-radius: 9px;
  padding: 10px 0;
  font-weight: 600;
  cursor: pointer;
}

.mode-switch {
  width: 100%;
  margin-top: 16px;
  background: transparent;
  border: none;
  color: var(--text-muted);
  font-size: 12.5px;
  cursor: pointer;
}
</style>
