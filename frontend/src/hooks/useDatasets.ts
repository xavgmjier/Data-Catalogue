import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { listDatasets } from "../api/datasets"
import type { ListParams } from "../types"
import { datasetKeys } from "../utils/queryKeys"

export const useDatasets = (params: ListParams) =>
  useQuery({
    queryKey: datasetKeys.list(params),
    queryFn: () => listDatasets(params),
    placeholderData: keepPreviousData,
    refetchInterval: 30_000,
  })
