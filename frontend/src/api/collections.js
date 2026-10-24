import { del, get, patch, post } from './client'

export function list() {
  return get('/collections')
}

export function create(name, mediaType) {
  return post('/collections', { name, media_type: mediaType })
}

export function rename(id, name) {
  return patch(`/collections/${id}`, { name })
}

export function remove(id) {
  return del(`/collections/${id}`)
}

export function tags(id) {
  return get(`/collections/${id}/tags`)
}

export function resetNotExperienced(id) {
  return post(`/collections/${id}/not-experienced/reset`)
}

export function createSub(parentId, name, mediaItemIds, fresh) {
  return post(`/collections/${parentId}/sub-collections`, { name, media_item_ids: mediaItemIds, fresh })
}

export function resetRatings(id) {
  return post(`/collections/${id}/ratings/reset`)
}

export function mergeIntoParent(id) {
  return post(`/collections/${id}/merge`)
}

export function addToSub(id, mediaItemIds) {
  return post(`/collections/${id}/items`, { media_item_ids: mediaItemIds })
}
