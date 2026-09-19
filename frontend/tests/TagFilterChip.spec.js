import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import TagFilterChip from '../src/components/TagFilterChip.vue'

describe('TagFilterChip', () => {
  it('offers the collection\'s tags as suggestions once the editor is open', async () => {
    const wrapper = mount(TagFilterChip, { props: { tag: null, suggestions: ['crime', 'scifi'] } })
    await wrapper.findAll('button').find((b) => b.text().includes('Tags')).trigger('click')

    const options = wrapper.findAll('datalist option')
    expect(options.map((o) => o.attributes('value'))).toEqual(['crime', 'scifi'])
  })

  it('links the input to the datalist so the browser shows the suggestions', async () => {
    const wrapper = mount(TagFilterChip, { props: { tag: null, suggestions: ['scifi'] } })
    await wrapper.findAll('button').find((b) => b.text().includes('Tags')).trigger('click')

    const listId = wrapper.find('datalist').attributes('id')
    expect(listId).toBeTruthy()
    expect(wrapper.find('input').attributes('list')).toBe(listId)
  })

  it('still works with no suggestions, since the filter is free text', async () => {
    const wrapper = mount(TagFilterChip, { props: { tag: null } })
    await wrapper.findAll('button').find((b) => b.text().includes('Tags')).trigger('click')

    await wrapper.find('input').setValue('scifi')
    await wrapper.find('input').trigger('keyup.enter')

    expect(wrapper.emitted('update:tag')).toEqual([['scifi']])
  })
})
