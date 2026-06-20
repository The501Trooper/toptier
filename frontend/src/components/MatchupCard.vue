<script setup>
const props = defineProps({
  item: { type: Object, required: true },
})

const emit = defineEmits(['pick', 'not-experienced'])
</script>

<template>
  <div class="matchup-card" @click="emit('pick', item.id)">
    <img v-if="item.poster_url" :src="item.poster_url" :alt="item.title" />
    <div v-else class="poster-placeholder">{{ item.media_type }}</div>
    <h3>{{ item.title }}</h3>
    <p v-if="item.summary">{{ item.summary }}</p>
    <div class="tags">
      <span v-for="tag in item.tags" :key="tag" class="tag">{{ tag }}</span>
    </div>
    <button type="button" @click.stop="emit('not-experienced', item.id)">
      Haven't watched/read/played this
    </button>
  </div>
</template>
