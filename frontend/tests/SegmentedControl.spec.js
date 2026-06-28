import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import SegmentedControl from '../src/components/SegmentedControl.vue'

const options = [
  { value: '', label: 'All' },
  { value: 'movie', label: 'Movies' },
  { value: 'tv', label: 'TV' },
]

describe('SegmentedControl', () => {
  it('marks the option matching modelValue as active', () => {
    const wrapper = mount(SegmentedControl, { props: { modelValue: 'tv', options } })
    const buttons = wrapper.findAll('button')
    expect(buttons[2].classes()).toContain('active')
    expect(buttons[0].classes()).not.toContain('active')
    expect(buttons[1].classes()).not.toContain('active')
  })

  it('emits update:modelValue with the clicked option value', async () => {
    const wrapper = mount(SegmentedControl, { props: { modelValue: '', options } })
    await wrapper.findAll('button')[1].trigger('click')
    expect(wrapper.emitted('update:modelValue')).toEqual([['movie']])
  })
})
