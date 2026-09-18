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

  it('accepts the plain variant', () => {
    const wrapper = mount(UiButton, { props: { variant: 'plain' } })
    expect(wrapper.classes()).toContain('variant-plain')
  })

  it('accepts the outline variant', () => {
    const wrapper = mount(UiButton, { props: { variant: 'outline' } })
    expect(wrapper.classes()).toContain('variant-outline')
  })

  it('renders an anchor with the given href when href is set, instead of a button', () => {
    const wrapper = mount(UiButton, { props: { href: '/api/export?format=json' }, slots: { default: 'Export' } })
    expect(wrapper.element.tagName).toBe('A')
    expect(wrapper.attributes('href')).toBe('/api/export?format=json')
    expect(wrapper.attributes('type')).toBeUndefined()
    expect(wrapper.classes()).toContain('ui-button')
  })

  it('still renders a button carrying variant/size classes when href is absent', () => {
    const wrapper = mount(UiButton, { props: { variant: 'ghost', size: 'sm' } })
    expect(wrapper.element.tagName).toBe('BUTTON')
    expect(wrapper.classes()).toEqual(expect.arrayContaining(['variant-ghost', 'size-sm']))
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
