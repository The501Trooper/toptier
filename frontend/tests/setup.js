// This project's jsdom environment provides `window` but no `localStorage`,
// so anything exercising persisted UI state needs one supplied here.
// Deliberately a real in-memory implementation rather than a vi.fn() stub, so
// tests can assert round-trip behavior (write, reload, read back) instead of
// asserting that a spy was called.
if (typeof globalThis.localStorage === 'undefined') {
  const store = new Map()

  const localStorageMock = {
    getItem: (key) => (store.has(String(key)) ? store.get(String(key)) : null),
    setItem: (key, value) => void store.set(String(key), String(value)),
    removeItem: (key) => void store.delete(String(key)),
    clear: () => store.clear(),
    key: (index) => [...store.keys()][index] ?? null,
    get length() {
      return store.size
    },
  }

  globalThis.localStorage = localStorageMock
  if (typeof globalThis.window !== 'undefined') {
    globalThis.window.localStorage = localStorageMock
  }
  // Tests that simulate storage being blocked spy on Storage.prototype, which
  // only exists if jsdom defined it; provide it so those spies have a target.
  if (typeof globalThis.Storage === 'undefined') {
    globalThis.Storage = function Storage() {}
    globalThis.Storage.prototype = localStorageMock
  }
}
