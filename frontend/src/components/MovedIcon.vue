<script setup>
defineProps({
  algorithmRating: { type: Number, default: null },
})
</script>

<template>
  <!-- Up-and-down arrows: this title's place was set by hand, not by matchups. -->
  <span
    class="moved-icon"
    role="img"
    :aria-label="algorithmRating == null ? 'Moved by hand' : `Moved by hand; algorithm score ${Math.round(algorithmRating)}`"
    :title="algorithmRating == null ? 'Moved by hand' : `Moved by hand. The algorithm scores it ${Math.round(algorithmRating)}.`"
  >
    <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">
      <path
        d="M5 13V3M5 3 2.5 5.5M5 3l2.5 2.5M11 3v10m0 0-2.5-2.5M11 13l2.5-2.5"
        fill="none"
        stroke="currentColor"
        stroke-width="1.6"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
  </span>
</template>

<style scoped>
.moved-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--tier-b);
  flex-shrink: 0;
}
</style>
