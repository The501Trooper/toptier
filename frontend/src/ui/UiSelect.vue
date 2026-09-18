<script setup>
const props = defineProps({
  modelValue: { type: [String, Number], default: '' },
  options: { type: Array, required: true },
})

const emit = defineEmits(['update:modelValue'])

function onChange(event) {
  // The DOM hands back a string; map it to the option's original value so
  // numeric ids stay numeric for consumers like the collections store.
  const match = props.options.find((o) => String(o.value) === event.target.value)
  emit('update:modelValue', match ? match.value : event.target.value)
}
</script>

<template>
  <select class="ui-select" :value="modelValue" @change="onChange">
    <option v-for="option in options" :key="option.value" :value="option.value">
      {{ option.label }}
    </option>
  </select>
</template>

<style scoped>
.ui-select {
  background: var(--bg-input);
  border: 1px solid var(--border-button);
  color: var(--text-primary);
  border-radius: var(--radius-chip);
  padding: 8px 10px;
  font-size: 13px;
  font-family: var(--font-body);
  cursor: pointer;
}
</style>
