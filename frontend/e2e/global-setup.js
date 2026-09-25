import { request } from '@playwright/test'

const BASE_URL = process.env.E2E_BASE_URL || 'http://localhost:8080'

// A fixed account rather than a random one per run, so repeated runs do not
// pile up users in a database that has no delete-user endpoint. Seeding is
// idempotent: everything below tolerates already existing.
const USER = 'e2e-fixture'
const PASSWORD = 'e2e-fixture-password'
const COLLECTION = 'E2E Fixture Movies'

// A 2x3 PNG as a data URI, so the poster loads without reaching the network
// and the layout is identical on every machine. A poster that fails to load
// would fall back to the placeholder and quietly test a different element.
const POSTER =
  'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAADCAYAAAC56t6BAAAAFUlEQVR4nGP8z8DwnwEJMOFUMVwUAF9lAgFa8PB9AAAAAElFTkSuQmCC'

const ITEMS = [
  {
    title: 'E2E Alpha',
    summary:
      'A summary long enough to wrap across several lines so the card is not sized by a single short line of text.',
    tags: ['alpha', 'fixture'],
  },
  {
    title: 'E2E Bravo',
    // Long on purpose: the descriptions this app imports run past six thousand
    // characters, and the clamp only matters for those.
    summary: (
      'A deliberately long description used to exercise the summary clamp. ' +
      'It repeats itself so that it wraps well past the collapsed line limit at any '
      + 'realistic card width, which is the only way to test that clamping and '
      + 'expanding actually work in a browser. '
    ).repeat(8),
    tags: ['bravo'],
  },
  { title: 'E2E Charlie', summary: 'Marked as not experienced.', tags: ['charlie'] },
]

async function seed() {
  const api = await request.newContext({ baseURL: BASE_URL })

  await api.post('/api/auth/register', { data: { username: USER, password: PASSWORD } })
  const login = await api.post('/api/auth/login', { data: { username: USER, password: PASSWORD } })
  if (!login.ok()) {
    throw new Error(
      `E2E seeding could not log in as ${USER} (${login.status()}). Is the stack running at ${BASE_URL}?`,
    )
  }

  // Rebuilt from scratch each run rather than topped up: seeding that only
  // adds missing titles silently keeps yesterday's fixture when the data in
  // this file changes, and the tests then assert against stale content.
  // Deleting the collection reclaims its items, so nothing accumulates.
  const existing = await (await api.get('/api/collections')).json()
  const stale = existing.find((c) => c.name === COLLECTION)
  if (stale) await api.delete(`/api/collections/${stale.id}`)

  const collection = await (
    await api.post('/api/collections', { data: { name: COLLECTION, media_type: 'movie' } })
  ).json()

  const created = {}

  for (const item of ITEMS) {
    const resp = await api.post('/api/media', {
      data: {
        title: item.title,
        media_type: 'movie',
        collection_id: collection.id,
        tags: item.tags,
        poster_url: POSTER,
        summary: item.summary,
      },
    })
    if (resp.ok()) created[item.title] = (await resp.json()).id
  }

  // One item has to sit in the not-interacted-with section for the leaderboard
  // toggle to render at all.
  const charlie = created['E2E Charlie']
  if (charlie) {
    await api.patch(`/api/media/${charlie}/stats?collection_id=${collection.id}`, {
      data: { not_experienced: true },
    })
  }

  await api.storageState({ path: './e2e/.auth.json' })
  await api.dispose()

  process.env.E2E_COLLECTION_ID = String(collection.id)
}

export default seed
