import type { ApiError } from '../types'

const DEFAULT_BASE = import.meta.env.VITE_API_BASE_URL ?? '/api'

/** When true, API methods serve typed mock presentation data. Flip off for FastAPI. */
export const USE_MOCK_API = import.meta.env.VITE_USE_MOCK_API !== 'false'

export class ApiClientError extends Error {
  code?: string
  details?: string
  status?: number

  constructor(error: ApiError & { status?: number }) {
    super(error.message)
    this.name = 'ApiClientError'
    this.code = error.code
    this.details = error.details
    this.status = error.status
  }
}

export async function apiFetch<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const url = `${DEFAULT_BASE}${path}`

  let response: Response
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
    })
  } catch {
    throw new ApiClientError({
      message: 'Unable to reach the decision API. Check network or backend availability.',
      code: 'NETWORK_ERROR',
    })
  }

  if (!response.ok) {
    let payload: ApiError = {
      message: `Request failed with status ${response.status}`,
      code: 'HTTP_ERROR',
    }
    try {
      payload = (await response.json()) as ApiError
    } catch {
      // keep default payload
    }
    throw new ApiClientError({ ...payload, status: response.status })
  }

  if (response.status === 204) {
    return undefined as T
  }

  return (await response.json()) as T
}

export function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

export function toQuery(params: Record<string, string | number>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    search.set(key, String(value))
  }
  return search.toString()
}
