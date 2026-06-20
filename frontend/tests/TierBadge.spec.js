import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import TierBadge from '../src/components/TierBadge.vue'

describe('TierBadge', () => {
  it('renders the tier letter as its text', () => {
    const wrapper = mount(TierBadge, { props: { tier: 'S' } })
    expect(wrapper.text()).toBe('S')
  })

  it.each([
    ['S', 'tier-s'],
    ['A', 'tier-a'],
    ['B', 'tier-b'],
    ['C', 'tier-c'],
    ['D', 'tier-d'],
  ])('applies the %s-tier CSS class', (tier, expectedClass) => {
    const wrapper = mount(TierBadge, { props: { tier } })
    expect(wrapper.classes()).toContain(expectedClass)
  })
})
