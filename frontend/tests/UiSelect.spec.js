import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import UiSelect from '../src/ui/UiSelect.vue'

const options = [
  { value: 1, label: 'Movies' },
  { value: 2, label: 'Games' },
]

describe('UiSelect', () => {
  it('renders a native select with one option per entry', () => {
    const wrapper = mount(UiSelect, { props: { modelValue: 1, options } })
    expect(wrapper.element.tagName).toBe('SELECT')
    const rendered = wrapper.findAll('option')
    expect(rendered).toHaveLength(2)
    expect(rendered[0].text()).toBe('Movies')
  })

  it('marks the option matching modelValue as selected', () => {
    const wrapper = mount(UiSelect, { props: { modelValue: 2, options } })
    expect(wrapper.element.value).toBe('2')
  })

  it('emits update:modelValue with the selected option value', async () => {
    const wrapper = mount(UiSelect, { props: { modelValue: 1, options } })
    // Note: wrapper.setValue() on the root VueWrapper of a mounted component
    // bypasses the DOM entirely (it calls vm.$emit directly per @vue/test-utils
    // 2.4.11), so it never exercises UiSelect's internal onChange mapping.
    // wrapper.find('select').setValue(...) drives a real DOM change event instead.
    await wrapper.find('select').setValue('2')
    expect(wrapper.emitted('update:modelValue')).toEqual([[2]])
  })
})
