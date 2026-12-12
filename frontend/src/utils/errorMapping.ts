import { isApiError } from "../api/http"

export const getFieldErrors = (error: unknown): Record<string, string> =>
  isApiError(error) ? error.fieldErrors : {}
