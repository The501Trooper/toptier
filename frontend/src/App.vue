<script setup>
import { useRoute } from 'vue-router'

import NavRail from './components/NavRail.vue'

const route = useRoute()
</script>

<template>
  <div id="app-root">
    <NavRail v-if="!route.meta.public" />
    <main :class="{ 'with-rail': !route.meta.public }">
      <router-view />
    </main>
  </div>
</template>

<style>
main.with-rail {
  margin-left: 208px;
  min-height: 100vh;
}

@media (max-width: 768px) {
  main.with-rail {
    margin-left: 0;
    padding-bottom: 58px;
  }
}
</style>
