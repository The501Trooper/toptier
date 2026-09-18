const BASE_URL = '/api'

export class ApiError extends Error {
  constructor(status, body) {
    super(body?.detail || `Request failed with status ${status}`)
    this.status = status
    this.body = body
  }
}

async function request(path, options = {}) {
  const isFormData = options.body instanceof FormData
  const resp = await fetch(`${BASE_URL}${path}`, {
    credentials: 'include',
    ...options,
    headers: isFormData ? undefined : { 'Content-Type': 'application/json', ...options.headers },
  })

  if (!resp.ok) {
    let body = null
    try {
      body = await resp.json()
    } catch {
      body = null
    }
    throw new ApiError(resp.status, body)
  }

  // 204/205 carry no body, and FastAPI still labels them application/json —
  // parsing one throws "Unexpected end of JSON input".
  if (resp.status === 204 || resp.status === 205) {
    return null
  }

  const contentType = resp.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return resp.json()
  }
  return resp.text()
}

export function get(path) {
  return request(path)
}

export function post(path, data) {
  const isFormData = data instanceof FormData
  return request(path, {
    method: 'POST',
    body: isFormData ? data : JSON.stringify(data),
  })
}

export function patch(path, data) {
  return request(path, { method: 'PATCH', body: JSON.stringify(data) })
}

export function del(path) {
  return request(path, { method: 'DELETE' })
}
