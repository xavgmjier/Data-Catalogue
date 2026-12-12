import type { ListParams } from "../types"

export const datasetKeys = {
  all: ["datasets"] as const,
  list: (params: ListParams) => ["datasets", "list", params] as const,
}
