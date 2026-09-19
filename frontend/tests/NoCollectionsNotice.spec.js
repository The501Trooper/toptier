import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import NoCollectionsNotice from '../src/components/NoCollectionsNotice.vue'

const stubs = { RouterLink: { template: '<a><slot /></a>', props: ['to'] } }

describe('NoCollectionsNotice', () => {
  it('explains why the screen is empty', () => {
    const wrapper = mount(NoCollectionsNotice, { global: { stubs } })
    expect(wrapper.text()).toContain('No collections yet')
  })

  it('points at Collections as the next step', () => {
    const wrapper = mount(NoCollectionsNotice, {
      global: { stubs: { RouterLink: { template: '<a :data-to="to"><slot /></a>', props: ['to'] } } },
    })
    const link = wrapper.find('a')
    expect(link.exists()).toBe(true)
    expect(link.text()).toContain('Create a collection')
  })
})
