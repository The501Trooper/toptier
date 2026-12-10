import { describe, expect, it } from 'vitest'

import { dropPosition, gapIndexFor } from '../src/composables/useDragReorder'

const rects = [0, 100, 200].map((top) => ({ top, height: 80 }))

describe('gapIndexFor', () => {
  it("gives a row's upper half to the gap above it and its lower half to the gap below", () => {
    expect(gapIndexFor(10, rects)).toBe(0)
    expect(gapIndexFor(50, rects)).toBe(1)
    expect(gapIndexFor(239, rects)).toBe(2)
    expect(gapIndexFor(260, rects)).toBe(3)
  })
})

describe('dropPosition', () => {
  it('counts positions in the list with the dragged item taken out', () => {
    expect(dropPosition(2, 0)).toBe(0)
    expect(dropPosition(0, 3)).toBe(2)
    expect(dropPosition(0, 2)).toBe(1)
  })

  it('is null for the two gaps either side of where the item already is', () => {
    expect(dropPosition(1, 1)).toBeNull()
    expect(dropPosition(1, 2)).toBeNull()
  })
})
