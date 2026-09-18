<script setup>
defineProps({
  variant: {
    type: String,
    default: 'secondary',
    validator: (v) => ['primary', 'secondary', 'ghost', 'danger', 'link'].includes(v),
  },
  size: {
    type: String,
    default: 'md',
    validator: (v) => ['sm', 'md'].includes(v),
  },
})
</script>

<template>
  <button type="button" class="ui-button" :class="[`variant-${variant}`, `size-${size}`]">
    <slot />
  </button>
</template>

<style scoped>
.ui-button {
  font-family: var(--font-body);
  border-radius: 9px;
  border: 1px solid transparent;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.size-md {
  font-size: 12.5px;
  padding: 8px 14px;
}

.size-sm {
  font-size: 11.5px;
  padding: 5px 9px;
}

.variant-primary {
  background: var(--accent);
  color: var(--text-on-accent);
  font-weight: 600;
}

.variant-secondary {
  background: var(--bg-raised);
  border-color: var(--border-button);
  color: var(--text-primary);
}

.variant-ghost {
  background: transparent;
  border-color: var(--border-button);
  color: var(--text-muted);
}

.variant-danger {
  background: var(--danger-tint);
  border-color: var(--danger);
  color: var(--danger-text);
}

.variant-link {
  background: transparent;
  border-color: transparent;
  padding: 0;
  border-radius: 0;
  color: var(--text-muted);
  font-size: 12.5px;
}

.ui-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>
