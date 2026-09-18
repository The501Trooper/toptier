import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import UiButton from '../src/ui/UiButton.vue'

describe('UiButton', () => {
  it('renders its slot as the button text', () => {
    const wrapper = mount(UiButton, { slots: { default: 'Save' } })
    expect(wrapper.element.tagName).toBe('BUTTON')
    expect(wrapper.text()).toBe('Save')
  })

  it('applies the variant and size classes', () => {
    const wrapper = mount(UiButton, { props: { variant: 'danger', size: 'sm' } })
    expect(wrapper.classes()).toContain('variant-danger')
    expect(wrapper.classes()).toContain('size-sm')
  })

  it('accepts the link variant', () => {
    const wrapper = mount(UiButton, { props: { variant: 'link' } })
    expect(wrapper.classes()).toContain('variant-link')
  })

  it('defaults to the secondary variant at medium size', () => {
    const wrapper = mount(UiButton)
    expect(wrapper.classes()).toContain('variant-secondary')
    expect(wrapper.classes()).toContain('size-md')
  })

  it('forwards a class from the parent so existing selectors keep matching', () => {
    const wrapper = mount(UiButton, { attrs: { class: 'choose-button' } })
    expect(wrapper.classes()).toContain('choose-button')
    expect(wrapper.classes()).toContain('ui-button')
  })

  it('forwards type and emits click', async () => {
    const wrapper = mount(UiButton, { attrs: { type: 'submit' } })
    expect(wrapper.attributes('type')).toBe('submit')
    await wrapper.trigger('click')
    expect(wrapper.emitted('click')).toHaveLength(1)
  })
})
