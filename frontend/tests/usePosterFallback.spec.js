import { describe, expect, it } from 'vitest'

import { usePosterFallback } from '../src/composables/usePosterFallback'

describe('usePosterFallback', () => {
  it('shows a poster that has a url and has not failed', () => {
    const { showPoster } = usePosterFallback()
    expect(showPoster('http://example/a.jpg')).toBe(true)
  })

  it('never shows a poster for an item with no url', () => {
    const { showPoster } = usePosterFallback()
    expect(showPoster(null)).toBe(false)
    expect(showPoster('')).toBe(false)
  })

  it('stops showing a poster once its url has failed to load', () => {
    const { showPoster, markFailed } = usePosterFallback()
    markFailed('http://example/dead.jpg')
    expect(showPoster('http://example/dead.jpg')).toBe(false)
  })

  it('fails only the url that errored, not its neighbours', () => {
    const { showPoster, markFailed } = usePosterFallback()
    markFailed('http://example/dead.jpg')
    // A tier row renders many posters; one dead url must not blank the rest.
    expect(showPoster('http://example/good.jpg')).toBe(true)
  })

  it('retries when an item gets a replacement url', () => {
    const { showPoster, markFailed } = usePosterFallback()
    markFailed('http://example/dead.jpg')
    expect(showPoster('http://example/replacement.jpg')).toBe(true)
  })

  it('ignores a failure reported without a url', () => {
    const { showPoster, markFailed } = usePosterFallback()
    markFailed(null)
    expect(showPoster('http://example/a.jpg')).toBe(true)
  })
})
