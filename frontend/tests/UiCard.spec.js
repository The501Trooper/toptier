import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import UiCard from '../src/ui/UiCard.vue'

describe('UiCard', () => {
  it('renders its slot content', () => {
    const wrapper = mount(UiCard, { slots: { default: '<p class="body">Panel content</p>' } })
    expect(wrapper.find('.body').text()).toBe('Panel content')
  })

  it('renders a heading when given a title', () => {
    const wrapper = mount(UiCard, { props: { title: 'Your collections' } })
    expect(wrapper.find('.ui-card-title').text()).toBe('Your collections')
  })

  it('omits the heading entirely when untitled', () => {
    const wrapper = mount(UiCard, { slots: { default: 'bare' } })
    // An empty heading would still take vertical space and be announced.
    expect(wrapper.find('.ui-card-title').exists()).toBe(false)
  })
})
