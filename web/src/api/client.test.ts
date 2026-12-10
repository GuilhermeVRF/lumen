import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, apiGet, apiPost } from './client'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status })
}

describe('api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('prefixes the path with /api and returns the parsed body', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ status: 'ok' }))
    vi.stubGlobal('fetch', fetchMock)

    const body = await apiGet<{ status: string }>('/health')

    expect(body).toEqual({ status: 'ok' })
    expect(fetchMock).toHaveBeenCalledWith('/api/health', expect.anything())
  })

  it('sends the CSRF header and a JSON body on writes', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ id: 1 }, 201))
    vi.stubGlobal('fetch', fetchMock)

    await apiPost('/categories', { name: 'Pets' })

    const init = fetchMock.mock.calls[0]![1] as RequestInit
    expect(init.method).toBe('POST')
    expect(init.body).toBe('{"name":"Pets"}')
    expect(init.headers).toMatchObject({
      'X-Requested-With': 'lumen',
      'Content-Type': 'application/json',
    })
  })

  it('throws ApiError carrying the API message and status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ detail: 'E-mail ou senha incorretos.' }, 401)),
    )

    const request = apiPost('/auth/login', {})

    await expect(request).rejects.toBeInstanceOf(ApiError)
    await expect(request).rejects.toMatchObject({
      status: 401,
      message: 'E-mail ou senha incorretos.',
    })
  })

  it('falls back to a generic message when the error body is not JSON', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('Bad Gateway', { status: 502 })))

    await expect(apiGet('/health')).rejects.toMatchObject({
      status: 502,
      message: 'Algo deu errado. Tente de novo.',
    })
  })
})
