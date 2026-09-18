import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import UiInput from '../src/ui/UiInput.vue'

describe('UiInput', () => {
  it('renders an input carrying modelValue', () => {
    const wrapper = mount(UiInput, { props: { modelValue: 'Dune' } })
    expect(wrapper.element.tagName).toBe('INPUT')
    expect(wrapper.element.value).toBe('Dune')
  })

  it('emits update:modelValue on input', async () => {
    const wrapper = mount(UiInput, { props: { modelValue: '' } })
    await wrapper.setValue('Arrakis')
    expect(wrapper.emitted('update:modelValue')).toEqual([['Arrakis']])
  })

  it('forwards type so input[type="text"] selectors keep matching', () => {
    const wrapper = mount(UiInput, { props: { modelValue: '' }, attrs: { type: 'text' } })
    expect(wrapper.attributes('type')).toBe('text')
  })
})
