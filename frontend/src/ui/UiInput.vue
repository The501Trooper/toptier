<script setup>
defineProps({
  modelValue: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue'])
</script>

<template>
  <input
    class="ui-input"
    :value="modelValue"
    @input="emit('update:modelValue', $event.target.value)"
  />
</template>

<style scoped>
.ui-input {
  background: var(--bg-input);
  border: 1px solid var(--border-button);
  color: var(--text-primary);
  border-radius: var(--radius-chip);
  padding: 8px 10px;
  font-size: 13px;
  font-family: var(--font-body);
}

.ui-input::placeholder {
  color: var(--text-faint);
}
</style>
