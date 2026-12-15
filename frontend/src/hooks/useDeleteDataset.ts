import { useMutation, useQueryClient } from '@tanstack/react-query'
import { deleteDataset } from '../api/datasets'
import { isApiError } from '../api/http'
import type { Dataset } from '../api/schemas'
import { notifyAlreadyRemoved, notifyDatasetDeleted, notifyError } from '../utils/notify'
import { datasetKeys } from '../utils/queryKeys'

export const useDeleteDataset = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (record: Pick<Dataset, 'id' | 'name'>) => deleteDataset(record.id),
    onSuccess: async (deleted) => {
      await queryClient.invalidateQueries({ queryKey: datasetKeys.all })
      notifyDatasetDeleted(deleted.name)
    },
    onError: async (error) => {
      if (!isApiError(error)) {
        notifyError()
        return
      }
      if (error.status === 404) {
        await queryClient.invalidateQueries({ queryKey: datasetKeys.all })
        notifyAlreadyRemoved()
        return
      }
      notifyError()
    },
  })
}
