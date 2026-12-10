// frontend/tests/MatchupCard.spec.js
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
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

describe('MatchupCard summary length', () => {
  // jsdom has no layout engine, so overflow has to be simulated: the real
  // clamping is covered by the browser layout suite in e2e/.
  function withOverflow(scrollHeight, clientHeight) {
    const scroll = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'scrollHeight')
    const client = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'clientHeight')
    Object.defineProperty(HTMLElement.prototype, 'scrollHeight', {
      configurable: true,
      get() {
        return this.classList?.contains('summary') ? scrollHeight : 0
      },
    })
    Object.defineProperty(HTMLElement.prototype, 'clientHeight', {
      configurable: true,
      get() {
        return this.classList?.contains('summary') ? clientHeight : 0
      },
    })
    return () => {
      if (scroll) Object.defineProperty(HTMLElement.prototype, 'scrollHeight', scroll)
      if (client) Object.defineProperty(HTMLElement.prototype, 'clientHeight', client)
    }
  }

  it('offers no expander when the summary already fits', async () => {
    const restore = withOverflow(80, 80)
    const wrapper = mount(MatchupCard, { props: { item } })
    await flushPromises()

    expect(wrapper.find('.summary-toggle').exists()).toBe(false)
    restore()
  })

  it('offers an expander when the summary is clipped', async () => {
    const restore = withOverflow(400, 100)
    const wrapper = mount(MatchupCard, { props: { item } })
    await flushPromises()

    expect(wrapper.find('.summary-toggle').text()).toContain('Show more')
    restore()
  })

  it('expands and collapses the summary in place', async () => {
    const restore = withOverflow(400, 100)
    const wrapper = mount(MatchupCard, { props: { item } })
    await flushPromises()

    await wrapper.find('.summary-toggle').trigger('click')
    expect(wrapper.find('.summary').classes()).toContain('expanded')
    expect(wrapper.find('.summary-toggle').text()).toContain('Show less')

    await wrapper.find('.summary-toggle').trigger('click')
    expect(wrapper.find('.summary').classes()).not.toContain('expanded')
    restore()
  })

  it('expanding does not count as choosing the card', async () => {
    const restore = withOverflow(400, 100)
    const wrapper = mount(MatchupCard, { props: { item } })
    await flushPromises()

    await wrapper.find('.summary-toggle').trigger('click')

    expect(wrapper.emitted('pick')).toBeUndefined()
    expect(wrapper.emitted('not-experienced')).toBeUndefined()
    restore()
  })

  it('collapses again when the next matchup arrives', async () => {
    const restore = withOverflow(400, 100)
    const wrapper = mount(MatchupCard, { props: { item } })
    await flushPromises()
    await wrapper.find('.summary-toggle').trigger('click')
    expect(wrapper.find('.summary').classes()).toContain('expanded')

    // Otherwise the next pair opens already expanded, which is jarring and
    // pushes Choose down before you have read anything.
    await wrapper.setProps({ item: { ...item, id: 99, title: 'Next' } })
    await flushPromises()

    expect(wrapper.find('.summary').classes()).not.toContain('expanded')
    restore()
  })
})


describe('MatchupCard year', () => {
  it('shows the year beside the title, so same-named titles can be told apart', () => {
    const wrapper = mount(MatchupCard, { props: { item: { ...item, year: 2021 } } })
    expect(wrapper.find('.title-row h3').text()).toBe('Dune2021')
    expect(wrapper.find('.title-row .year').text()).toBe('2021')
  })

  it('shows no year when the title has none', () => {
    const wrapper = mount(MatchupCard, { props: { item } })
    expect(wrapper.find('.title-row .year').exists()).toBe(false)
  })
})
