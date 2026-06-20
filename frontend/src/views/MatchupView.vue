<script setup>
import { onMounted } from 'vue'

import MatchupCard from '../components/MatchupCard.vue'
import { useMatchupStore } from '../stores/matchup'

const matchup = useMatchupStore()

onMounted(() => {
  matchup.loadMatchup()
})

function applyFilters(event) {
  const form = event.target
  matchup.setFilters(form.media_type.value, form.tag.value)
  matchup.loadMatchup()
}

function pick(winnerId) {
  const loserId = matchup.items.find((item) => item.id !== winnerId).id
  matchup.submitWinner(winnerId, loserId)
}

function notExperienced(itemId) {
  matchup.submitNotExperienced(itemId)
}
</script>

<template>
  <div class="matchup-view">
    <form class="filters" @submit.prevent="applyFilters">
      <select name="media_type">
        <option value="">All types</option>
        <option value="movie">Movie</option>
        <option value="tv">TV</option>
        <option value="game">Game</option>
        <option value="book">Book</option>
      </select>
      <input name="tag" type="text" placeholder="Filter by tag" />
      <button type="submit">Apply filters</button>
    </form>

    <p v-if="matchup.error" class="error">{{ matchup.error }}</p>

    <div v-else class="matchup-pair">
      <MatchupCard
        v-for="item in matchup.items"
        :key="item.id"
        :item="item"
        @pick="pick"
        @not-experienced="notExperienced"
      />
    </div>
  </div>
</template>
