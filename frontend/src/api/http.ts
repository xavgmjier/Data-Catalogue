import type { ApiError, ApiErrorBody } from "../types"

const REQUEST_TIMEOUT_MS = 10_000

const UNKNOWN_ERROR_BODY: ApiErrorBody = {
  code: "unknown_error",
  message: "Unexpected response from the server",
}

const NETWORK_ERROR_BODY: ApiErrorBody = {
  code: "network_error",
  message: "Could not reach the server",
}

export const createApiError = (
  status: number,
  body: ApiErrorBody,
  retryAfter: number | null,
): ApiError =>
  Object.assign(new Error(body.message), {
    name: "ApiError",
    status,
    code: body.code,
    fieldErrors: body.errors ?? {},
    retryAfter,
  })

export const isApiError = (value: unknown): value is ApiError =>
  value instanceof Error && value.name === "ApiError"

export const request = async <T>(path: string, init: RequestInit = {}): Promise<T> => {
  const headers = new Headers(init.headers)
  if (init.body !== undefined) {
    headers.set("Content-Type", "application/json")
  }
  try {
    const response = await fetch(path, {
      ...init,
      headers,
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    })
    if (!response.ok) {
      throw await buildResponseError(response)
    }
    return (await response.json()) as T
  } catch (error) {
    if (isApiError(error)) {
      throw error
    }
    throw createApiError(0, NETWORK_ERROR_BODY, null)
  }
}

const buildResponseError = async (response: Response): Promise<ApiError> =>
  createApiError(response.status, await readErrorBody(response), readRetryAfter(response))

const readErrorBody = async (response: Response): Promise<ApiErrorBody> => {
  try {
    const parsed: unknown = await response.json()
    return isApiErrorBody(parsed) ? parsed : UNKNOWN_ERROR_BODY
  } catch {
    return UNKNOWN_ERROR_BODY
  }
}

const isApiErrorBody = (value: unknown): value is ApiErrorBody => {
  if (typeof value !== "object" || value === null) {
    return false
  }
  const body = value as { code?: unknown; message?: unknown; errors?: unknown }
  return (
    typeof body.code === "string" &&
    typeof body.message === "string" &&
    (body.errors === undefined || isFieldErrors(body.errors))
  )
}

const isFieldErrors = (value: unknown): value is Record<string, string> => {
  if (typeof value !== "object" || value === null) {
    return false
  }
  return Object.values(value).every(message => typeof message === "string")
}

const readRetryAfter = (response: Response): number | null => {
  const header = response.headers.get("Retry-After")
  if (header === null) {
    return null
  }
  const seconds = Number(header)
  return Number.isFinite(seconds) ? seconds : null
}
