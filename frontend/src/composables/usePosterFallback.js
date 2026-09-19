import { ref } from 'vue'

/**
 * Tracks poster urls that failed to load, so a dead link falls back to the
 * same placeholder an item with no poster gets.
 *
 * Without this a broken url renders as raw alt text, which reads as a bug
 * rather than a missing image. Keyed by url rather than by item, so the same
 * dead poster is only discovered once wherever it appears, and swapping in a
 * replacement url is retried rather than permanently written off.
 */
export function usePosterFallback() {
  const failedUrls = ref(new Set())

  function markFailed(url) {
    if (url) failedUrls.value.add(url)
  }

  function showPoster(url) {
    return Boolean(url) && !failedUrls.value.has(url)
  }

  return { showPoster, markFailed }
}
