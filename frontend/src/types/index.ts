// The shapes of the dataset API, mirroring its snake_case field names exactly.
// The body types live in the schemas and are re-exported here so existing
// imports keep working; ListParams and ApiError stay local.

import type {
  ApiErrorBody,
  Dataset,
  DatasetInput,
  DeletedDataset,
  ListResponse,
} from '../api/schemas'

export type { ApiErrorBody, Dataset, DatasetInput, DeletedDataset, ListResponse }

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
