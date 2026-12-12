import type { Dataset, DatasetInput, DeletedDataset, ListParams, ListResponse } from "../types"
import { request } from "./http"

export const listDatasets = async (params: ListParams): Promise<ListResponse> => {
  const searchParams = new URLSearchParams()
  if (params.q) {
    searchParams.set("q", params.q)
  }

  if (params.tag) {
    searchParams.set("tag", params.tag)
  }

  searchParams.set("limit", String(params.limit))
  searchParams.set("offset", String(params.offset))
  const query = searchParams.toString()
  return request<ListResponse>(`/v1/datasets${query ? `?${query}` : ""}`)
}

export const createDataset = async (input: DatasetInput): Promise<Dataset> => {
  const response = await request<{ data: Dataset }>("/v1/datasets", {
    method: "POST",
    body: JSON.stringify(input),
  })
  return response.data
}

export const deleteDataset = async (id: string): Promise<DeletedDataset> => {
  const response = await request<{ data: DeletedDataset }>(
    `/v1/datasets/${encodeURIComponent(id)}`,
    { method: "DELETE" },
  )
  return response.data
}
