<script setup>
defineProps({
  variant: {
    type: String,
    default: 'secondary',
    validator: (v) => ['primary', 'secondary', 'ghost', 'danger', 'outline', 'plain'].includes(v),
  },
  size: {
    type: String,
    default: 'md',
    validator: (v) => ['sm', 'md'].includes(v),
  },
  // When set, UiButton renders an <a> carrying the same variant/size classes
  // instead of a <button> — this is what lets a download link or a
  // router-free navigation share the same primitive as a real button.
  href: {
    type: String,
    default: null,
  },
})
</script>

<template>
  <component
    :is="href ? 'a' : 'button'"
    :type="href ? undefined : 'button'"
    :href="href ?? undefined"
    class="ui-button"
    :class="[`variant-${variant}`, `size-${size}`]"
  >
    <slot />
  </component>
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

.variant-outline {
  background: transparent;
  border-color: var(--accent);
  color: var(--accent-text);
}

/* Chromeless text control. Intentionally ignores `size` — it always renders
   at a fixed 12.5px with no padding, since it's meant to read as inline
   text rather than a sized control. See UI_CONVENTIONS.md. */
.variant-plain {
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
