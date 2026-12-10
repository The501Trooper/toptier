import { del, get, post } from './client'

export function getConnection() {
  return get('/integrations/steam/connection')
}

export function connect(profile, apiKey) {
  // An empty key means "use the server's STEAM_API_KEY", so send null rather
  // than an empty string and let the backend fall back.
  return post('/integrations/steam/connection', { profile, api_key: apiKey || null })
}

export function disconnect() {
  return del('/integrations/steam/connection')
}

export function importLibrary(collectionId, minPlaytimeMinutes = 0, enrichSummaries = false, skipUnplayed = false) {
  return post('/ingest/steam', {
    collection_id: collectionId,
    min_playtime_minutes: minPlaytimeMinutes,
    enrich_summaries: enrichSummaries,
    skip_unplayed: skipUnplayed,
  })
}

export function syncPlayed() {
  return post('/ingest/steam/sync')
}
