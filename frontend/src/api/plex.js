import { del, get, post } from './client'

export function getConnection() {
  return get('/integrations/plex/connection')
}

export function connect(serverUrl, token) {
  return post('/integrations/plex/connection', { server_url: serverUrl, token })
}

export function disconnect() {
  return del('/integrations/plex/connection')
}

export function getSections() {
  return get('/integrations/plex/sections')
}

export function importSections(sectionKeys, collectionId) {
  return post('/ingest/plex', { section_keys: sectionKeys, collection_id: collectionId })
}
