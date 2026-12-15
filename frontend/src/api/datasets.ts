import type { ListParams } from '../types'
import { request } from './http'
import {
  createResponseSchema,
  deleteResponseSchema,
  listResponseSchema,
  type Dataset,
  type DatasetInput,
  type DeletedDataset,
  type ListResponse,
} from './schemas'

export const listDatasets = async (params: ListParams): Promise<ListResponse> => {
  const searchParams = new URLSearchParams()
  if (params.tag) {
    searchParams.set('tag', params.tag)
  }
  searchParams.set('limit', String(params.limit))
  searchParams.set('offset', String(params.offset))
  const query = searchParams.toString()
  return request(`/v1/datasets${query ? `?${query}` : ''}`, listResponseSchema)
}

export const createDataset = async (input: DatasetInput): Promise<Dataset> => {
  const response = await request('/v1/datasets', createResponseSchema, {
    method: 'POST',
    body: JSON.stringify(input),
  })
  return response.data
}

export const deleteDataset = async (id: string): Promise<DeletedDataset> => {
  const response = await request(`/v1/datasets/${encodeURIComponent(id)}`, deleteResponseSchema, {
    method: 'DELETE',
  })
  return response.data
}
