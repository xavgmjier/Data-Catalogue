import type { ZodType } from 'zod'
import type { ApiError } from '../types'
import { apiErrorBodySchema, type ApiErrorBody } from './schemas'

const REQUEST_TIMEOUT_MS = 10_000

const UNKNOWN_ERROR_BODY: ApiErrorBody = {
  code: 'unknown_error',
  message: 'Unexpected response from the server',
}

const NETWORK_ERROR_BODY: ApiErrorBody = {
  code: 'network_error',
  message: 'Could not reach the server',
}

const INVALID_RESPONSE_BODY: ApiErrorBody = {
  code: 'invalid_response',
  message: 'Unexpected response from the server',
}

export const createApiError = (status: number, body: ApiErrorBody): ApiError =>
  Object.assign(new Error(body.message), {
    name: 'ApiError',
    status,
    code: body.code,
    fieldErrors: body.errors ?? {},
  })

export const isApiError = (value: unknown): value is ApiError =>
  value instanceof Error && value.name === 'ApiError'

export const request = async <T>(
  path: string,
  schema: ZodType<T>,
  init: RequestInit = {},
): Promise<T> => {
  const headers = new Headers(init.headers)
  if (init.body !== undefined) {
    headers.set('Content-Type', 'application/json')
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
    const parsed = schema.safeParse(await readJson(response))
    if (!parsed.success) {
      // A 2xx body that is not valid JSON or does not match the schema is a
      // broken server, not an unreachable one, so it never becomes a network error.
      throw createApiError(response.status, INVALID_RESPONSE_BODY)
    }
    return parsed.data
  } catch (error) {
    if (isApiError(error)) {
      throw error
    }
    throw createApiError(0, NETWORK_ERROR_BODY)
  }
}

const readJson = async (response: Response): Promise<unknown> => {
  try {
    return await response.json()
  } catch {
    return undefined
  }
}

const buildResponseError = async (response: Response): Promise<ApiError> =>
  createApiError(response.status, await readErrorBody(response))

const readErrorBody = async (response: Response): Promise<ApiErrorBody> => {
  const parsed = apiErrorBodySchema.safeParse(await readJson(response))
  return parsed.success ? parsed.data : UNKNOWN_ERROR_BODY
}
