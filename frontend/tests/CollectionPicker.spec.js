import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import CollectionPicker from '../src/components/CollectionPicker.vue'
import { useCollectionsStore } from '../src/stores/collections'

describe('CollectionPicker', () => {
  let store

  beforeEach(() => {
    setActivePinia(createPinia())
    store = useCollectionsStore()
    store.items = [
      { id: 1, name: 'Movies', media_type: 'movie', item_count: 3 },
      { id: 2, name: 'Games', media_type: 'game', item_count: 1 },
    ]
    store.selectedId = 1
  })

  it('renders one option per collection in the store', () => {
    const wrapper = mount(CollectionPicker)
    const options = wrapper.findAll('option')
    expect(options).toHaveLength(2)
    expect(options[0].text()).toBe('Movies')
    expect(options[1].text()).toBe('Games')
  })

  it('selecting a collection updates the store with a Number and emits change', async () => {
    const wrapper = mount(CollectionPicker)
    await wrapper.find('select').setValue('2')
    expect(store.selectedId).toBe(2)
    expect(wrapper.emitted('change')).toHaveLength(1)
  })

  it('can show the media type alongside the name', () => {
    const wrapper = mount(CollectionPicker, { props: { showMediaType: true } })
    expect(wrapper.findAll('option')[0].text()).toBe('Movies (movie)')
  })

  it("prefixes a sub-collection with its parent's name and lists it beneath the parent", () => {
    store.items = [
      { id: 3, name: 'Marvel', media_type: 'movie', item_count: 2, parent_id: 1 },
      ...store.items,
    ]
    const wrapper = mount(CollectionPicker)
    expect(wrapper.findAll('option').map((o) => o.text())).toEqual(['Movies', 'Movies › Marvel', 'Games'])
  })
})
