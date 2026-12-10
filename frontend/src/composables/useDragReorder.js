import { onBeforeUnmount, ref } from 'vue'

// How far the pointer must travel before a press becomes a drag, so a plain
// click never moves anything.
const DRAG_THRESHOLD = 4
// Within this distance of the viewport's top or bottom edge a drag scrolls
// the list, faster the closer it gets.
const SCROLL_EDGE = 70
const MAX_SCROLL_SPEED = 18

/**
 * Which gap a pointer at `y` is over: 0 is above the first row, rows.length
 * below the last. A row's upper half belongs to the gap above it.
 */
export function gapIndexFor(y, rects) {
  for (let i = 0; i < rects.length; i += 1) {
    if (y < rects[i].top + rects[i].height / 2) return i
  }
  return rects.length
}

/**
 * The item's new index once it is taken out of the list and dropped into
 * `gap`, or null when that is where it already was.
 */
export function dropPosition(fromIndex, gap) {
  const position = gap > fromIndex ? gap - 1 : gap
  return position === fromIndex ? null : position
}

// Not every environment that renders the list paints frames (tests, some
// embedded webviews), so fall back to a timer.
const nextFrame = (fn) => (globalThis.requestAnimationFrame ?? ((cb) => setTimeout(cb, 16)))(fn)
const cancelFrame = (id) => (globalThis.cancelAnimationFrame ?? clearTimeout)(id)

function scrollParent(element) {
  for (let node = element?.parentElement; node; node = node.parentElement) {
    const { overflowY } = getComputedStyle(node)
    if ((overflowY === 'auto' || overflowY === 'scroll') && node.scrollHeight > node.clientHeight) return node
  }
  return document.scrollingElement || document.documentElement
}

/**
 * Pointer-driven reordering for a vertical list, working the same for mouse,
 * touch and pen. Native HTML drag and drop has no touch support, which is why
 * this is built on pointer events instead.
 *
 * A mouse can drag a row from anywhere on it; touch and pen must start on
 * the row's handle, so that swiping the list still scrolls it.
 *
 * `rows()` returns the row elements in order; `onDrop(fromIndex, position)`
 * is called once per completed drag that changes the order.
 */
export function useDragReorder({ rows, onDrop }) {
  const dragIndex = ref(null)
  const gapIndex = ref(null)

  let pressIndex = null
  let startY = 0
  let lastY = 0
  let scrollFrame = null
  let scroller = null

  function updateGap() {
    const rects = rows().map((row) => row.getBoundingClientRect())
    gapIndex.value = gapIndexFor(lastY, rects)
  }

  function autoScroll() {
    scrollFrame = null
    if (dragIndex.value === null) return
    const viewport = window.innerHeight
    let speed = 0
    if (lastY < SCROLL_EDGE) speed = -MAX_SCROLL_SPEED * (1 - lastY / SCROLL_EDGE)
    else if (lastY > viewport - SCROLL_EDGE) speed = MAX_SCROLL_SPEED * (1 - (viewport - lastY) / SCROLL_EDGE)
    if (speed !== 0) {
      scroller.scrollTop += speed
      updateGap()
    }
    scrollFrame = nextFrame(autoScroll)
  }

  function onMove(event) {
    lastY = event.clientY
    if (dragIndex.value === null) {
      if (Math.abs(lastY - startY) < DRAG_THRESHOLD) return
      dragIndex.value = pressIndex
      scroller = scrollParent(rows()[0])
      document.body.classList.add('is-reordering')
      scrollFrame = nextFrame(autoScroll)
    }
    event.preventDefault?.()
    updateGap()
  }

  function finish(commit) {
    const from = dragIndex.value
    const gap = gapIndex.value
    window.removeEventListener('pointermove', onMove)
    window.removeEventListener('pointerup', onUp)
    window.removeEventListener('pointercancel', onCancel)
    window.removeEventListener('keydown', onKey)
    if (scrollFrame !== null) cancelFrame(scrollFrame)
    scrollFrame = null
    document.body.classList.remove('is-reordering')
    dragIndex.value = null
    gapIndex.value = null
    pressIndex = null
    if (commit && from !== null && gap !== null) {
      const position = dropPosition(from, gap)
      if (position !== null) onDrop(from, position)
    }
  }

  function onUp() {
    finish(true)
  }

  function onCancel() {
    finish(false)
  }

  function onKey(event) {
    if (event.key === 'Escape') finish(false)
  }

  function press(event, index) {
    if (event.button !== undefined && event.button !== 0) return
    const target = event.target instanceof Element ? event.target : null
    const onHandle = Boolean(target?.closest('.drag-handle'))
    if (!onHandle && target?.closest('button, a, input')) return
    if (event.pointerType && event.pointerType !== 'mouse' && !onHandle) return

    pressIndex = index
    startY = event.clientY
    lastY = event.clientY
    window.addEventListener('pointermove', onMove, { passive: false })
    window.addEventListener('pointerup', onUp)
    window.addEventListener('pointercancel', onCancel)
    window.addEventListener('keydown', onKey)
  }

  /** The gap to mark as the drop target, or null when the drop would change nothing. */
  function indicatorGap() {
    if (dragIndex.value === null || gapIndex.value === null) return null
    return dropPosition(dragIndex.value, gapIndex.value) === null ? null : gapIndex.value
  }

  onBeforeUnmount(() => finish(false))

  return { dragIndex, gapIndex, press, indicatorGap }
}
