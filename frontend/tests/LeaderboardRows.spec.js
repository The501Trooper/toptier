import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import LeaderboardListRow from '../src/components/LeaderboardListRow.vue'
import LeaderboardTierRow from '../src/components/LeaderboardTierRow.vue'

function makeEntry(overrides = {}) {
  return {
    id: 1,
    title: 'Dune',
    media_type: 'movie',
    poster_url: null,
    elo_rating: 1723.4,
    match_count: 8,
    tier: 'B',
    tags: ['scifi', 'epic'],
    ...overrides,
  }
}

describe('LeaderboardListRow', () => {
  it('shows the rank, title and a rounded Elo', () => {
    const wrapper = mount(LeaderboardListRow, { props: { entry: makeEntry(), rank: 4 } })

    expect(wrapper.find('.rank').text()).toBe('4')
    expect(wrapper.find('.title').text()).toBe('Dune')
    // Elo is stored as a float but a fractional rating reads as noise.
    expect(wrapper.find('.elo').text()).toBe('1723')
  })

  it('marks only the top three ranks', () => {
    const top = mount(LeaderboardListRow, { props: { entry: makeEntry(), rank: 3 } })
    const rest = mount(LeaderboardListRow, { props: { entry: makeEntry(), rank: 4 } })

    expect(top.find('.rank').classes()).toContain('top')
    expect(rest.find('.rank').classes()).not.toContain('top')
  })

  it('lists the media type and tags in the subline', () => {
    const wrapper = mount(LeaderboardListRow, { props: { entry: makeEntry(), rank: 1 } })
    expect(wrapper.find('.subline').text()).toBe('movie · scifi, epic')
  })

  it('survives an entry with no tags', () => {
    const wrapper = mount(LeaderboardListRow, { props: { entry: makeEntry({ tags: undefined }), rank: 1 } })
    expect(wrapper.find('.subline').text()).toBe('movie ·')
  })

  it('falls back to the placeholder when the thumbnail url is dead', async () => {
    const entry = makeEntry({ poster_url: 'http://example/dead.jpg' })
    const wrapper = mount(LeaderboardListRow, { props: { entry, rank: 1 } })

    expect(wrapper.find('img').exists()).toBe(true)
    await wrapper.find('img').trigger('error')

    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.find('.thumb-placeholder').text()).toBe('movie')
  })
})

describe('LeaderboardTierRow', () => {
  const entries = [
    makeEntry({ id: 1, title: 'One' }),
    makeEntry({ id: 2, title: 'Two' }),
    makeEntry({ id: 3, title: 'Three' }),
    makeEntry({ id: 4, title: 'Four' }),
  ]

  it('shows the tier letter with its Elo floor', () => {
    const wrapper = mount(LeaderboardTierRow, { props: { tierLetter: 'S', entries } })

    expect(wrapper.find('.tier-letter').text()).toBe('S')
    expect(wrapper.find('.tier-floor').text()).toBe('>1800')
  })

  it('labels every tier with the bands the backend actually uses (tier.py)', () => {
    const floors = Object.fromEntries(
      ['S', 'A', 'B', 'C', 'D'].map((letter) => [
        letter,
        mount(LeaderboardTierRow, { props: { tierLetter: letter, entries } }).find('.tier-floor').text(),
      ]),
    )
    expect(floors).toEqual({ S: '>1800', A: '1600+', B: '1400+', C: '1200+', D: '<1200' })
  })

  it('badges the top three of the S tier only', () => {
    const s = mount(LeaderboardTierRow, { props: { tierLetter: 'S', entries } })
    const a = mount(LeaderboardTierRow, { props: { tierLetter: 'A', entries } })

    // Rank badges mean "best overall", which is only meaningful in the top tier.
    expect(s.findAll('.rank-badge').map((b) => b.text())).toEqual(['1', '2', '3'])
    expect(a.findAll('.rank-badge')).toHaveLength(0)
  })

  it('uses a label with no floor for the not-interacted-with row', () => {
    const wrapper = mount(LeaderboardTierRow, {
      props: { label: 'Not interacted with', entries, danger: true },
    })

    expect(wrapper.find('.tier-letter').text()).toBe('Not interacted with')
    // These items have no rank and no Elo band, so a floor would be a lie.
    expect(wrapper.find('.tier-floor').exists()).toBe(false)
    expect(wrapper.classes()).toContain('danger')
  })

  it('renders one thumbnail per entry', () => {
    const wrapper = mount(LeaderboardTierRow, { props: { tierLetter: 'B', entries } })
    expect(wrapper.findAll('.poster-thumb')).toHaveLength(4)
  })

  it('falls back only for the entry whose poster is dead', async () => {
    const mixed = [
      makeEntry({ id: 1, title: 'Dead', poster_url: 'http://example/dead.jpg' }),
      makeEntry({ id: 2, title: 'Fine', poster_url: 'http://example/fine.jpg' }),
    ]
    const wrapper = mount(LeaderboardTierRow, { props: { tierLetter: 'B', entries: mixed } })

    expect(wrapper.findAll('img')).toHaveLength(2)
    await wrapper.findAll('img')[0].trigger('error')

    expect(wrapper.findAll('img')).toHaveLength(1)
    expect(wrapper.find('.poster-thumb-placeholder').text()).toBe('Dead')
  })
})


describe('year display', () => {
  it('shows the year after the title in a list row', () => {
    const wrapper = mount(LeaderboardListRow, { props: { entry: makeEntry({ year: 1984 }), rank: 1 } })
    expect(wrapper.find('.title .year').text()).toBe('1984')
  })

  it('names the year in a tier row placeholder', () => {
    const wrapper = mount(LeaderboardTierRow, {
      props: { tierLetter: 'B', entries: [makeEntry({ year: 1984 })] },
    })
    expect(wrapper.find('.poster-thumb-placeholder').text()).toBe('Dune (1984)')
  })
})
