import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, del, get, patch, post } from '../src/api/client'

beforeEach(() => {
  global.fetch = vi.fn()
})

afterEach(() => {
  vi.restoreAllMocks()
})

function jsonResponse(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => body,
  }
}

describe('api client', () => {
  it('get() sends credentials and returns parsed JSON', async () => {
    global.fetch.mockResolvedValue(jsonResponse(200, { username: 'alice' }))
    const result = await get('/auth/me')
    expect(result).toEqual({ username: 'alice' })
    const [url, options] = global.fetch.mock.calls[0]
    expect(url).toBe('/api/auth/me')
    expect(options.credentials).toBe('include')
  })

  it('post() sends a JSON body with the right content type', async () => {
    global.fetch.mockResolvedValue(jsonResponse(201, { id: 1 }))
    await post('/media', { title: 'Dune' })
    const [, options] = global.fetch.mock.calls[0]
    expect(options.method).toBe('POST')
    expect(options.body).toBe(JSON.stringify({ title: 'Dune' }))
    expect(options.headers['Content-Type']).toBe('application/json')
  })

  it('post() with FormData omits the JSON content type and body is untouched', async () => {
    global.fetch.mockResolvedValue(jsonResponse(200, { imported: [] }))
    const form = new FormData()
    form.append('file', new Blob(['x']), 'list.json')
    await post('/ingest/file', form)
    const [, options] = global.fetch.mock.calls[0]
    expect(options.body).toBe(form)
    expect(options.headers).toBeUndefined()
  })

  it('patch() sends a PATCH request', async () => {
    global.fetch.mockResolvedValue(jsonResponse(200, { not_experienced: true }))
    await patch('/media/1/stats', { not_experienced: true })
    const [, options] = global.fetch.mock.calls[0]
    expect(options.method).toBe('PATCH')
  })

  it('del() resolves on a 204 with no body instead of failing to parse JSON', async () => {
    // FastAPI labels its empty 204 responses application/json, so parsing one
    // throws "Unexpected end of JSON input".
    global.fetch.mockResolvedValue({
      ok: true,
      status: 204,
      headers: new Map([['content-type', 'application/json']]),
      json: async () => {
        throw new SyntaxError('Unexpected end of JSON input')
      },
    })
    await expect(del('/collections/1')).resolves.toBeNull()
  })

  it('throws ApiError with status and body on non-2xx response', async () => {
    global.fetch.mockResolvedValue(jsonResponse(401, { detail: 'Not authenticated' }))
    await expect(get('/auth/me')).rejects.toMatchObject({
      status: 401,
      body: { detail: 'Not authenticated' },
    })
    await expect(get('/auth/me')).rejects.toBeInstanceOf(ApiError)
  })
})
