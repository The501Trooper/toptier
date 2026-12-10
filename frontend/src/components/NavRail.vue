<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'
import { useCollectionsStore } from '../stores/collections'
import UiButton from '../ui/UiButton.vue'
import BrandMark from './BrandMark.vue'

const auth = useAuthStore()
const collections = useCollectionsStore()
const router = useRouter()
const route = useRoute()

const exportOpen = ref(false)
const exportError = ref('')

watch(
  () => route.fullPath,
  () => {
    exportOpen.value = false
    exportError.value = ''
  },
)

const NAV_ITEMS = [
  { name: 'matchup', label: 'Matchup' },
  { name: 'leaderboard', label: 'Leaderboard' },
  { name: 'import', label: 'Import' },
  { name: 'collections', label: 'Collections' },
  { name: 'settings', label: 'Settings' },
]

async function handleLogout() {
  await auth.logout()
  router.push({ name: 'login' })
}

function exportUrl(format) {
  if (!collections.selectedId) return ''
  const params = new URLSearchParams({ format, collection_id: collections.selectedId })
  return `/api/export?${params.toString()}`
}

async function copyRankedList() {
  const url = exportUrl('markdown')
  if (!url) return
  exportError.value = ''
  try {
    const response = await fetch(url)
    if (!response.ok) throw new Error(`Export failed with status ${response.status}`)
    await navigator.clipboard.writeText(await response.text())
    exportOpen.value = false
  } catch {
    exportError.value = 'Could not copy the ranked list.'
  }
}
</script>

<template>
  <nav class="nav-rail">
    <div class="brand">
      <BrandMark />
      <span class="brand-name">MediaRanker</span>
    </div>

    <div class="nav-items">
      <router-link
        v-for="item in NAV_ITEMS"
        :key="item.name"
        :to="{ name: item.name }"
        class="nav-item"
        active-class="active"
      >
        <span class="nav-icon" />
        <span class="nav-label">{{ item.label }}</span>
      </router-link>
    </div>

    <div class="nav-spacer" />

    <div class="nav-footer">
      <div v-if="auth.user" class="session">
        <span class="avatar" />
        <span class="username">{{ auth.user.username }}</span>
        <UiButton variant="ghost" size="sm" @click="handleLogout">Switch user</UiButton>
      </div>

      <div class="export-menu">
        <UiButton variant="ghost" class="export-trigger" @click="exportOpen = !exportOpen">
          Export ▾
        </UiButton>
        <div v-if="exportOpen" class="export-dropdown">
          <template v-if="collections.selectedId">
            <UiButton variant="plain" class="export-item" :href="exportUrl('markdown')" download>Export as Markdown</UiButton>
            <UiButton variant="plain" class="export-item" :href="exportUrl('json')" download>Export as JSON</UiButton>
            <hr />
            <UiButton variant="plain" class="export-item" @click="copyRankedList">Copy ranked list to clipboard</UiButton>
            <p v-if="exportError" class="export-error">{{ exportError }}</p>
          </template>
          <p v-else class="export-error">Select a collection first.</p>
        </div>
      </div>
    </div>

    <div class="bottom-tabs">
      <router-link
        v-for="item in NAV_ITEMS"
        :key="item.name"
        :to="{ name: item.name }"
        class="tab-item"
        active-class="active"
      >
        <span class="nav-icon" />
        <span class="nav-label">{{ item.label }}</span>
      </router-link>
    </div>
  </nav>
</template>

<style scoped>
.nav-rail {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  width: 208px;
  background: var(--bg-rail);
  border-right: 1px solid var(--border-hairline);
  padding: 18px 14px;
  display: flex;
  flex-direction: column;
  font-family: var(--font-body);
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 24px;
}

.brand-mark {
  width: 26px;
  height: 26px;
}

.brand-name {
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 15px;
  color: var(--text-primary);
}

.nav-items {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 10px;
  border-radius: 9px;
  text-decoration: none;
  color: var(--text-muted);
  font-size: 13.5px;
}

.nav-icon {
  width: 16px;
  height: 16px;
  border-radius: 4px;
  background: var(--bg-icon);
}

.nav-item.active {
  background: var(--accent-tint);
  color: var(--accent-text);
}

.nav-item.active .nav-icon {
  background: var(--accent);
}

.nav-spacer {
  flex: 1;
}

.nav-footer {
  border-top: 1px solid var(--border-hairline);
  padding-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.session {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text-muted);
}

.avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--bg-avatar);
}

.username {
  flex: 1;
  color: var(--text-primary);
}

.export-menu {
  position: relative;
}

.export-trigger {
  width: 100%;
}

.export-dropdown {
  position: absolute;
  bottom: calc(100% + 6px);
  left: 0;
  right: 0;
  background: var(--bg-raised);
  border: 1px solid var(--border-button);
  border-radius: 9px;
  padding: 6px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  box-shadow: var(--shadow-panel);
}

.export-dropdown .export-item {
  width: 100%;
  justify-content: flex-start;
  /* justify-content places the text run within the button; it says nothing
     about how that run's own lines align once the label wraps. Without this,
     "Copy ranked list to clipboard" centres both its lines while the
     single-line items above stay left-aligned. */
  text-align: left;
  text-decoration: none;
  padding: 6px 8px;
  border-radius: 6px;
}

.export-error {
  margin: 0;
  padding: 6px 8px;
  font-size: 11.5px;
  color: var(--text-muted);
}

.export-dropdown hr {
  border: none;
  border-top: 1px solid var(--border-hairline);
  margin: 2px 0;
}

.bottom-tabs {
  display: none;
}

@media (max-width: 768px) {
  .nav-rail {
    top: auto;
    width: 100%;
    height: 58px;
    flex-direction: row;
    align-items: center;
    border-right: none;
    border-top: 1px solid var(--border-hairline);
    padding: 0;
  }

  .brand,
  .nav-items,
  .nav-spacer,
  .nav-footer {
    display: none;
  }

  .bottom-tabs {
    display: flex;
    width: 100%;
    height: 100%;
  }

  .tab-item {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    text-decoration: none;
    color: var(--text-faint);
  }

  .tab-item .nav-icon {
    width: 16px;
    height: 16px;
  }

  .tab-item .nav-label {
    font-size: 11px;
  }

  .tab-item.active {
    color: var(--accent-text);
  }

  .tab-item.active .nav-icon {
    background: var(--accent);
  }
}
</style>
