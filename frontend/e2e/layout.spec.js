import { expect, test } from '@playwright/test'

/**
 * Layout regression coverage.
 *
 * These assert geometry, not pixels. Every layout bug this project has shipped
 * was a geometry bug — a poster cropped to the wrong aspect, a card growing to
 * fill the viewport, a control losing its alignment and going full width — and
 * geometry states the intent ("both candidates fit on screen") rather than
 * "these pixels changed". It also avoids per-platform screenshot baselines,
 * which differ between a Windows dev machine and Linux CI and would need
 * re-approving on every deliberate change.
 *
 * jsdom cannot do this: it has no layout engine and reports every box as 0x0.
 * That is precisely why these bugs got past the unit suite.
 */

const BOTTOM_NAV_MOBILE = 58

async function gotoMatchup(page) {
  await page.goto('/')
  // The first test runs against a freshly started stack, where the first
  // matchup can take longer than the default 5s to arrive.
  await expect(page.locator('.matchup-card').first()).toBeVisible({ timeout: 15_000 })
  // The poster must be the real image, settled, before anything measures it:
  // a poster that fails swaps to the placeholder and detaches mid-measurement.
  await expect(page.locator('.matchup-card .poster').first()).toBeVisible()
}

test.describe('matchup layout', () => {
  test('poster keeps a portrait aspect instead of being cropped to a strip', async ({ page }) => {
    await gotoMatchup(page)

    const poster = page.locator('.matchup-card').first().locator('.poster, .poster-placeholder')
    const box = await poster.boundingBox()

    // 2:3 portrait. This was width:100% with a fixed 300px height, which at
    // desktop card widths rendered a ~2.3:1 landscape slice of the artwork.
    expect(box.height / box.width).toBeCloseTo(1.5, 1)
  })

  test('every poster on screen keeps that aspect, not just the first', async ({ page }) => {
    await gotoMatchup(page)

    const posters = page.locator('.matchup-card .poster, .matchup-card .poster-placeholder')
    const count = await posters.count()
    expect(count).toBeGreaterThan(1)

    for (let i = 0; i < count; i += 1) {
      const box = await posters.nth(i).boundingBox()
      expect(box.height / box.width, `poster ${i} aspect`).toBeCloseTo(1.5, 1)
    }
  })

  test('desktop places the poster beside the text, not above it', async ({ page }) => {
    test.skip(test.info().project.name !== 'desktop', 'desktop layout only')
    await gotoMatchup(page)

    const card = page.locator('.matchup-card').first()
    const poster = await card.locator('.poster, .poster-placeholder').boundingBox()
    const metadata = await card.locator('.metadata').boundingBox()

    // Stacked, a correctly-proportioned poster is taller than the window.
    expect(poster.x + poster.width).toBeLessThanOrEqual(metadata.x + 1)
  })

  test('mobile keeps both candidates and both Choose buttons on screen', async ({ page }) => {
    test.skip(test.info().project.name !== 'mobile', 'mobile layout only')
    await gotoMatchup(page)

    const viewport = page.viewportSize()
    const usableBottom = viewport.height - BOTTOM_NAV_MOBILE

    const chooseButtons = page.locator('.choose-button')
    await expect(chooseButtons).toHaveCount(2)

    for (let i = 0; i < 2; i += 1) {
      const box = await chooseButtons.nth(i).boundingBox()
      // A comparison you have to scroll between is not a comparison.
      expect(box.y + box.height, `Choose button ${i} within the fold`).toBeLessThanOrEqual(usableBottom)
    }
  })

  test('mobile cards are sized by their content, not stretched to fill the column', async ({ page }) => {
    test.skip(test.info().project.name !== 'mobile', 'mobile layout only')
    await gotoMatchup(page)

    // The fold check above is the symptom; this is the cause. `flex: 1` is
    // correct on desktop, where the row makes it mean width, and wrong here,
    // where the column makes it mean height — the cards then grow to fill the
    // page and push the second candidate down. With only two short cards on a
    // tall phone that growth can still fit above the fold, so asserting the
    // rule catches it where asserting the symptom alone does not.
    const grow = await page
      .locator('.matchup-card')
      .evaluateAll((els) => els.map((el) => getComputedStyle(el).flexGrow))

    expect(grow.length).toBe(2)
    expect(grow, 'cards must not flex-grow inside the stacked column').toEqual(['0', '0'])
  })

  test('mobile does not scroll sideways', async ({ page }) => {
    test.skip(test.info().project.name !== 'mobile', 'mobile layout only')
    await gotoMatchup(page)

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    )
    expect(overflow).toBeLessThanOrEqual(0)
  })
})

test.describe('leaderboard layout', () => {
  test('the reset control is sized by its content rather than filling the row', async ({ page }) => {
    await page.goto('/leaderboard')
    const reset = page.locator('.reset-not-experienced')
    await expect(reset).toBeVisible()

    const box = await reset.boundingBox()
    const header = await page.locator('.skipped-header').boundingBox()

    // The invariant is that the control is sized by its content, not stretched
    // across the row — when a rule carrying align-self: flex-start was once
    // deleted along with the button chrome beside it, the control silently
    // matched its container exactly. The slack below is what tells them apart.
    expect(box.width).toBeLessThanOrEqual(header.width - 24)
  })

  test('the skipped tier is visible without expanding anything', async ({ page }) => {
    await page.goto('/leaderboard')

    // It used to hide behind a collapsed toggle, which made a growing pile of
    // skipped titles easy to forget entirely.
    await expect(page.locator('.skipped-section')).toBeVisible()
    await expect(page.locator('.skipped-tile').first()).toBeVisible()
  })

  test('tier rows do not scroll the page sideways', async ({ page }) => {
    await page.goto('/leaderboard')
    await expect(page.locator('.tier-row').first()).toBeVisible()

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    )
    expect(overflow).toBeLessThanOrEqual(0)
  })
})

test.describe('summary length', () => {
  // Scoped to the fixture item with the deliberately long description rather
  // than "the first card with a toggle": at mobile's tighter three-line clamp
  // both cards legitimately have one, and that filter then matches two
  // elements.
  const longCard = (page) => page.locator('.matchup-card').filter({ hasText: 'E2E Bravo' })

  test('a long description is clamped and can be expanded in place', async ({ page }) => {
    await gotoMatchup(page)

    const card = longCard(page)
    const toggle = card.locator('.summary-toggle')
    const summary = card.locator('.summary')
    await expect(toggle).toBeVisible()
    await expect(toggle).toHaveText(/Show more/)

    const collapsed = (await summary.boundingBox()).height

    await toggle.click()
    await expect(toggle).toHaveText(/Show less/)
    expect((await summary.boundingBox()).height).toBeGreaterThan(collapsed)

    await toggle.click()
    expect((await summary.boundingBox()).height).toBeCloseTo(collapsed, 0)
  })

  test('an expanded description stays bounded rather than running off the page', async ({ page }) => {
    await gotoMatchup(page)

    const card = longCard(page)
    await card.locator('.summary-toggle').click()

    // Expanded still scrolls internally, so a six-thousand-character blurb
    // cannot dwarf the poster beside it.
    expect((await card.locator('.summary').boundingBox()).height).toBeLessThanOrEqual(310)
  })

  test('a description that fits gets no expander', async ({ page }) => {
    // Desktop only: the clamp is five lines here and three on mobile, and the
    // fixture's shorter summary wraps past three at phone width — so it
    // correctly gets an expander there, and there is no viewport-independent
    // card that never needs one.
    test.skip(test.info().project.name !== 'desktop', 'clamp height differs per breakpoint')
    await gotoMatchup(page)

    const shortCard = page.locator('.matchup-card').filter({ hasText: 'E2E Alpha' })
    await expect(shortCard).toBeVisible()
    await expect(shortCard.locator('.summary-toggle')).toHaveCount(0)
  })
})
