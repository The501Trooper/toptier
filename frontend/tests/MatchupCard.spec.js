// frontend/tests/MatchupCard.spec.js
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import MatchupCard from '../src/components/MatchupCard.vue'

const item = {
  id: 1,
  title: 'Dune',
  media_type: 'movie',
  poster_url: null,
  summary: 'A desert planet.',
  tags: ['scifi'],
}

describe('MatchupCard', () => {
  it('does not emit pick when clicking the card outside the Choose button', async () => {
    const wrapper = mount(MatchupCard, { props: { item } })
    await wrapper.trigger('click')
    expect(wrapper.emitted('pick')).toBeUndefined()
  })

  it('emits not-experienced when its button is clicked, without also emitting pick', async () => {
    const wrapper = mount(MatchupCard, { props: { item } })
    await wrapper.find('.not-experienced-button').trigger('click')
    expect(wrapper.emitted('not-experienced')).toEqual([[1]])
    expect(wrapper.emitted('pick')).toBeUndefined()
  })

  it('emits pick (not not-experienced) when the Choose button is clicked', async () => {
    const wrapper = mount(MatchupCard, { props: { item } })
    await wrapper.find('.choose-button').trigger('click')
    expect(wrapper.emitted('pick')).toEqual([[1]])
    expect(wrapper.emitted('not-experienced')).toBeUndefined()
  })

  it('renders a placeholder when poster_url is missing', () => {
    const wrapper = mount(MatchupCard, { props: { item } })
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.find('.poster-placeholder').text()).toBe('movie')
  })

  it('renders the poster image when poster_url is present', () => {
    const withPoster = { ...item, poster_url: 'http://example/dune.jpg' }
    const wrapper = mount(MatchupCard, { props: { item: withPoster } })
    expect(wrapper.find('img').attributes('src')).toBe('http://example/dune.jpg')
  })

  it('falls back to the placeholder when the poster url fails to load', async () => {
    const withPoster = { ...item, poster_url: 'http://example/dead.jpg' }
    const wrapper = mount(MatchupCard, { props: { item: withPoster } })

    expect(wrapper.find('img').exists()).toBe(true)
    await wrapper.find('img').trigger('error')

    // A dead url used to render as raw alt text, which reads as a bug rather
    // than a missing image.
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.find('.poster-placeholder').text()).toBe('movie')
  })
})
