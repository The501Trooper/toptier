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
  collections.tree.map(({ collection: c }) => {
    // A sub-collection's name alone ("Marvel") doesn't say which ranking it
    // came from, so it is prefixed with its parent's.
    const parent = c.parent_id != null ? collections.byId(c.parent_id) : null
    const name = parent ? `${parent.name} › ${c.name}` : c.name
    return {
      value: c.id,
      label: props.showMediaType ? `${name} (${c.media_type})` : name,
    }
  }),
)

function onSelect(id) {
  collections.select(id)
  emit('change')
}
</script>

<template>
  <UiSelect :model-value="collections.selectedId" :options="options" @update:model-value="onSelect" />
</template>
