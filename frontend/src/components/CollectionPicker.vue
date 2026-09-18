<script setup>
import { computed } from 'vue'

import { useCollectionsStore } from '../stores/collections'
import UiSelect from '../ui/UiSelect.vue'

const props = defineProps({
  showMediaType: { type: Boolean, default: false },
})

const emit = defineEmits(['change'])

const collections = useCollectionsStore()

const options = computed(() =>
  collections.items.map((c) => ({
    value: c.id,
    label: props.showMediaType ? `${c.name} (${c.media_type})` : c.name,
  })),
)

function onSelect(id) {
  collections.select(id)
  emit('change')
}
</script>

<template>
  <UiSelect :model-value="collections.selectedId" :options="options" @update:model-value="onSelect" />
</template>
