import { get } from './client'

export function searchTitles(collectionId, query) {
  const params = new URLSearchParams({ collection_id: collectionId, q: query })
  return get(`/search?${params.toString()}`)
}
