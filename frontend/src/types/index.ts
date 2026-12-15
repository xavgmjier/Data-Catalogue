// The types that are not API bodies: the list query parameters and the error
// thrown by the HTTP layer. The body types live in the schemas.

export interface ListParams {
  tag?: string | null
  limit: number
  offset: number
}

export interface ApiError extends Error {
  status: number
  code: string
  fieldErrors: Record<string, string>
}
