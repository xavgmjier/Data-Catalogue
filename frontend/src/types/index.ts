// The shapes of the dataset API, mirroring its snake_case field names exactly.

export interface Dataset {
  id: string
  name: string
  owner: string
  description: string
  tags: string[]
  summary: string
  created_at: string
}

export interface DatasetInput {
  name: string
  owner: string
  description: string
}

export interface DeletedDataset {
  id: string
  name: string
}

export interface Pagination {
  total: number
  limit: number
  offset: number
}

export interface ListParams {
  q?: string
  tag?: string | null
  limit: number
  offset: number
}

export interface ListResponse {
  data: Dataset[]
  meta: { pagination: Pagination }
}

export interface ApiErrorBody {
  code: string
  message: string
  errors?: Record<string, string>
}

export interface ApiError extends Error {
  status: number
  code: string
  fieldErrors: Record<string, string>
  retryAfter: number | null
}
