<script setup>
import { onMounted, ref } from 'vue'

import { get, patch } from '../api/client'
import TierBadge from '../components/TierBadge.vue'

const ranked = ref([])
const notExperienced = ref([])
const mediaType = ref('')
const tag = ref('')

async function load() {
  const params = new URLSearchParams()
  if (mediaType.value) params.set('media_type', mediaType.value)
  if (tag.value) params.set('tag', tag.value)
  const query = params.toString() ? `?${params.toString()}` : ''
  const board = await get(`/leaderboard${query}`)
  ranked.value = board.ranked
  notExperienced.value = board.not_experienced
}

async function markExperienced(itemId) {
  await patch(`/media/${itemId}/stats`, { not_experienced: false })
  await load()
}

function exportUrl(format) {
  const params = new URLSearchParams({ format })
  if (mediaType.value) params.set('media_type', mediaType.value)
  if (tag.value) params.set('tag', tag.value)
  return `/api/export?${params.toString()}`
}

onMounted(load)
</script>

<template>
  <div class="leaderboard-view">
    <form class="filters" @submit.prevent="load">
      <select v-model="mediaType">
        <option value="">All types</option>
        <option value="movie">Movie</option>
        <option value="tv">TV</option>
        <option value="game">Game</option>
        <option value="book">Book</option>
      </select>
      <input v-model="tag" type="text" placeholder="Filter by tag" />
      <button type="submit">Apply filters</button>
      <a :href="exportUrl('markdown')" download>Export Markdown</a>
      <a :href="exportUrl('json')" download>Export JSON</a>
    </form>

    <table>
      <thead>
        <tr>
          <th>Rank</th>
          <th>Poster</th>
          <th>Title</th>
          <th>Elo</th>
          <th>Tier</th>
          <th>Matches</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(entry, index) in ranked" :key="entry.id">
          <td>{{ index + 1 }}</td>
          <td><img v-if="entry.poster_url" :src="entry.poster_url" :alt="entry.title" width="40" /></td>
          <td>{{ entry.title }}</td>
          <td>{{ Math.round(entry.elo_rating) }}</td>
          <td><TierBadge :tier="entry.tier" /></td>
          <td>{{ entry.match_count }}</td>
        </tr>
      </tbody>
    </table>

    <section v-if="notExperienced.length" class="not-experienced">
      <h3>Not yet experienced</h3>
      <ul>
        <li v-for="entry in notExperienced" :key="entry.id">
          {{ entry.title }}
          <button type="button" @click="markExperienced(entry.id)">Mark as experienced</button>
        </li>
      </ul>
    </section>
  </div>
</template>
