<script setup>
defineProps({
  modelValue: { type: String, default: '' },
  options: { type: Array, required: true },
})

const emit = defineEmits(['update:modelValue'])
</script>

<template>
  <div class="segmented-control">
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      :value="option.value"
      :class="{ active: option.value === modelValue }"
      @click="emit('update:modelValue', option.value)"
    >
      {{ option.label }}
    </button>
  </div>
</template>

<style scoped>
.segmented-control {
  display: inline-flex;
  background: var(--bg-raised);
  border: 1px solid var(--border-button);
  border-radius: 9px;
  padding: 2px;
  gap: 2px;
}

.segmented-control button {
  border: none;
  background: transparent;
  color: var(--text-muted);
  font-size: 12.5px;
  padding: 6px 12px;
  border-radius: 7px;
  cursor: pointer;
}

.segmented-control button.active {
  background: var(--accent);
  color: var(--text-on-accent);
}
</style>
