<script setup>
const props = defineProps({
  tier: { type: String, required: true },
})

const TIER_CLASSES = {
  S: 'tier-s',
  A: 'tier-a',
  B: 'tier-b',
  C: 'tier-c',
  D: 'tier-d',
}
</script>

<template>
  <span class="tier-badge" :class="TIER_CLASSES[props.tier]">{{ props.tier }}</span>
</template>

<style scoped>
.tier-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 7px;
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 13px;
}

.tier-s {
  background: color-mix(in srgb, var(--tier-s) 16%, transparent);
  border: 1px solid color-mix(in srgb, var(--tier-s) 45%, transparent);
  color: var(--tier-s);
}

.tier-a {
  background: color-mix(in srgb, var(--tier-a) 16%, transparent);
  border: 1px solid color-mix(in srgb, var(--tier-a) 45%, transparent);
  color: var(--tier-a);
}

.tier-b {
  background: color-mix(in srgb, var(--tier-b) 16%, transparent);
  border: 1px solid color-mix(in srgb, var(--tier-b) 45%, transparent);
  color: var(--tier-b);
}

.tier-c {
  background: color-mix(in srgb, var(--tier-c) 16%, transparent);
  border: 1px solid color-mix(in srgb, var(--tier-c) 45%, transparent);
  color: var(--tier-c);
}

.tier-d {
  background: color-mix(in srgb, var(--tier-d) 16%, transparent);
  border: 1px solid color-mix(in srgb, var(--tier-d) 45%, transparent);
  color: var(--tier-d);
}
</style>
