export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

function detailOf(body: unknown): string | null {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string' && detail) return detail
  if (Array.isArray(detail)) return 'Some of the details were not accepted. Check them and try again.'
  return null
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      // The server refuses actions without X-Dashboard, which other websites cannot send.
      headers: { 'Content-Type': 'application/json', 'X-Dashboard': '1' },
      ...init,
    })
  } catch {
    throw new ApiError(0, 'The collections server did not answer. Check that it is running.')
  }
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(
      response.status,
      detailOf(body) ?? `The server answered with an error (${response.status}).`,
    )
  }
  return body as T
}

export function post<T>(path: string, body: unknown = {}): Promise<T> {
  return request<T>(path, { method: 'POST', body: JSON.stringify(body) })
}
