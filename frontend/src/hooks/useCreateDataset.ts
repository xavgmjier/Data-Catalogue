import { useMutation, useQueryClient } from "@tanstack/react-query"
import { createDataset } from "../api/datasets"
import { notifyDatasetAdded } from "../utils/notify"
import { datasetKeys } from "../utils/queryKeys"

export const useCreateDataset = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: createDataset,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: datasetKeys.all })
      notifyDatasetAdded()
    },
  })
}
