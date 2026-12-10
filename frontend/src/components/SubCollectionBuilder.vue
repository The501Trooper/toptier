<script setup>
import { computed, onMounted, ref } from 'vue'

import { get } from '../api/client'
import { titleWithYear } from '../composables/titleWithYear'
import { useCollectionsStore } from '../stores/collections'
import SegmentedControl from '../ui/SegmentedControl.vue'
import UiButton from '../ui/UiButton.vue'
import UiInput from '../ui/UiInput.vue'

const props = defineProps({
  parent: { type: Object, required: true },
  // An existing sub-collection to add more of the parent's titles to. Without
  // one, the builder creates a new sub-collection.
  target: { type: Object, default: null },
})

const emit = defineEmits(['created', 'added', 'cancel'])

const collections = useCollectionsStore()
const name = ref('')
const filter = ref('')
const ratings = ref('keep')
const entries = ref([])
const chosen = ref(new Set())
const loading = ref(true)
const error = ref('')

const RATING_OPTIONS = [
  { value: 'keep', label: 'Keep my rankings' },
  { value: 'fresh', label: 'Start fresh' },
]

// The parent's leaderboard already lists every title it holds, in rank order,
// which is the order someone scanning for "all the Marvel ones" expects.
async function titleIds(collectionId) {
  const board = await get(`/leaderboard?collection_id=${collectionId}`)
  return new Set([...(board?.ranked ?? []), ...(board?.not_experienced ?? [])].map((e) => e.id))
}

onMounted(async () => {
  try {
    const board = await get(`/leaderboard?collection_id=${props.parent.id}`)
    // Titles the target already holds are left out rather than shown
    // pre-selected, since deselecting one would not remove it.
    const present = props.target ? await titleIds(props.target.id) : new Set()
    entries.value = [
      ...(board?.ranked ?? []).map((e, i) => ({ ...e, rank: i + 1 })),
      ...(board?.not_experienced ?? []).map((e) => ({ ...e, rank: null })),
    ].filter((e) => !present.has(e.id))
  } catch (err) {
    error.value = err.body?.detail || `Could not load the titles in ${props.parent.name}.`
  } finally {
    loading.value = false
  }
})

// Matches tags as well as titles, so a tag like "superhero" can pull in a
// whole group at once.
const shown = computed(() => {
  const needle = filter.value.trim().toLowerCase()
  if (!needle) return entries.value
  return entries.value.filter(
    (e) => titleWithYear(e).toLowerCase().includes(needle) || e.tags.some((t) => t.toLowerCase().includes(needle)),
  )
})

function toggle(id) {
  const next = new Set(chosen.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  chosen.value = next
}

function chooseShown() {
  chosen.value = new Set([...chosen.value, ...shown.value.map((e) => e.id)])
}

function clearChosen() {
  chosen.value = new Set()
}

async function submit() {
  if (chosen.value.size === 0) return
  if (props.target) {
    error.value = ''
    try {
      const added = await collections.addToSub(props.target.id, [...chosen.value])
      emit('added', added)
    } catch (err) {
      error.value = err.body?.detail || 'Failed to add the titles.'
    }
    return
  }
  if (!name.value.trim()) return
  error.value = ''
  try {
    const created = await collections.createSub(
      props.parent.id,
      name.value.trim(),
      [...chosen.value],
      ratings.value === 'fresh',
    )
    emit('created', created)
  } catch (err) {
    error.value = err.body?.detail || 'Failed to create the sub-collection.'
  }
}
</script>

<template>
  <form class="sub-builder" @submit.prevent="submit">
    <p v-if="target" class="intro">
      Add more titles from <strong>{{ parent.name }}</strong> to <strong>{{ target.name }}</strong>. They start from
      their {{ parent.name }} rating and get compared early.
    </p>
    <p v-else class="intro">
      Pick titles from <strong>{{ parent.name }}</strong>. They come across with their posters and tags; nothing is
      re-imported.
    </p>

    <div v-if="!target" class="controls">
      <UiInput v-model="name" type="text" placeholder="Name (e.g. Marvel)" required class="name-input" />
      <SegmentedControl v-model="ratings" :options="RATING_OPTIONS" />
    </div>
    <p v-if="!target" class="hint">
      {{
        ratings === 'fresh'
          ? 'Every title starts level, so you rank this group from scratch.'
          : 'Titles keep their current ratings from ' + parent.name + '.'
      }}
    </p>

    <div class="controls">
      <UiInput v-model="filter" type="search" placeholder="Filter by title or tag" class="filter-input" />
      <UiButton size="sm" variant="ghost" @click="chooseShown">Select shown</UiButton>
      <UiButton size="sm" variant="ghost" @click="clearChosen">Clear</UiButton>
    </div>

    <p v-if="loading" class="hint">Loading titles…</p>
    <ul v-else class="title-list">
      <li v-for="entry in shown" :key="entry.id">
        <UiButton
          size="sm"
          :variant="chosen.has(entry.id) ? 'outline' : 'ghost'"
          :aria-pressed="chosen.has(entry.id)"
          class="title-toggle"
          @click="toggle(entry.id)"
        >
          <span class="rank">{{ entry.rank ?? '–' }}</span>
          <span class="title">{{ titleWithYear(entry) }}</span>
          <span v-if="entry.rank === null" class="skipped">skipped</span>
        </UiButton>
      </li>
      <li v-if="shown.length === 0" class="hint">
        {{ entries.length === 0 && target ? `Every title in ${parent.name} is already here.` : 'No titles match.' }}
      </li>
    </ul>

    <div class="actions">
      <span class="count">{{ chosen.size }} selected</span>
      <UiButton variant="ghost" @click="emit('cancel')">Cancel</UiButton>
      <UiButton type="submit" variant="primary" :disabled="chosen.size === 0 || (!target && !name.trim())">
        {{ target ? 'Add titles' : 'Create sub-collection' }}
      </UiButton>
    </div>
    <p v-if="error" class="error">{{ error }}</p>
  </form>
</template>

<style scoped>
.sub-builder {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px;
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card);
  background: var(--bg-raised);
}

.intro,
.hint {
  margin: 0;
  font-size: 12.5px;
  color: var(--text-muted);
}

.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.name-input,
.filter-input {
  flex: 1;
  min-width: 160px;
}

.title-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 320px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.title-toggle {
  width: 100%;
  justify-content: flex-start;
  text-align: left;
}

.rank {
  font-family: var(--font-mono);
  color: var(--text-faint);
  min-width: 2.5em;
}

.title {
  flex: 1;
}

.skipped {
  color: var(--text-faint);
}

.actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.count {
  flex: 1;
  font-size: 12.5px;
  color: var(--text-muted);
}

.error {
  margin: 0;
  color: var(--danger-text);
  font-size: 12.5px;
}
</style>
