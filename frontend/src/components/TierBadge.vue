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
