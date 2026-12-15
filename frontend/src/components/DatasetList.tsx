import { Alert, Button, Group, Loader, Pagination, Stack, Text } from '@mantine/core'
import { useEffect } from 'react'
import { useDatasets } from '../hooks/useDatasets'
import type { ListParams } from '../types'
import { getTotalPages } from '../utils/pagination'
import { DatasetRow } from './DatasetRow'

interface DatasetListProps {
  params: ListParams
  page: number
  onPageChange: (page: number) => void
  onTagClick: (tag: string) => void
}

export const DatasetList = ({ params, page, onPageChange, onTagClick }: DatasetListProps) => {
  const datasets = useDatasets(params)
  const response = datasets.data

  // The page the user is on can disappear, for example when the last dataset
  // of the last page is deleted here or removed by a poll; move back to the
  // last page that remains.
  useEffect(() => {
    if (response !== undefined) {
      const totalPages = getTotalPages(response.meta.pagination.total)
      if (page > totalPages) {
        onPageChange(totalPages)
      }
    }
  }, [response, page, onPageChange])

  // A failed load matters only when there is nothing on screen; if a
  // background refresh fails, the list stays up.
  if (datasets.isError && response === undefined) {
    return (
      <Alert color="red">
        <Group justify="space-between">
          <Text>Could not load the datasets.</Text>
          <Button variant="light" color="red" onClick={() => datasets.refetch()}>
            Retry
          </Button>
        </Group>
      </Alert>
    )
  }

  if (datasets.isLoading) {
    return (
      <Group justify="center" py="xl">
        <Loader />
      </Group>
    )
  }

  if (response === undefined) {
    return null
  }

  const total = response.meta.pagination.total

  if (total === 0) {
    return (
      <Text c="dimmed">
        {params.tag ? `No datasets with the tag "${params.tag}".` : 'No datasets yet.'}
      </Text>
    )
  }
  // An empty page of a non-empty list is a page that just disappeared;
  // the effect above moves back to the last page.
  if (response.data.length === 0) {
    return null
  }

  const totalPages = getTotalPages(total)

  return (
    <Stack gap="md" style={datasets.isPlaceholderData ? { opacity: 0.6 } : undefined}>
      <Text size="sm" c="dimmed">
        {total === 1 ? '1 dataset' : `${total} datasets`}
      </Text>
      {response.data.map((record) => (
        <DatasetRow key={record.id} record={record} onTagClick={onTagClick} />
      ))}
      {totalPages > 1 && (
        <Group justify="center">
          <Pagination total={totalPages} value={page} onChange={onPageChange} />
        </Group>
      )}
    </Stack>
  )
}
