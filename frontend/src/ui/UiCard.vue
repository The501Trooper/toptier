<script setup>
defineProps({
  title: { type: String, default: '' },
})
</script>

<template>
  <section class="ui-card">
    <h3 v-if="title" class="ui-card-title">{{ title }}</h3>
    <slot />
  </section>
</template>

<style scoped>
.ui-card {
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card);
  padding: 18px;
}

.ui-card-title {
  font-family: var(--font-display);
  font-size: 14px;
  margin: 0 0 12px;
}
</style>
