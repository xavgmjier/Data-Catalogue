import { Alert, Button, Group, Loader, Stack, Text } from "@mantine/core"
import { useDatasets } from "../hooks/useDatasets"
import type { ListParams } from "../types"
import { DatasetRow } from "./DatasetRow"

interface DatasetListProps {
  params: ListParams
}

export const DatasetList = ({ params }: DatasetListProps) => {
  const datasets = useDatasets(params)
  const filtersActive = Boolean(params.q) || Boolean(params.tag)

  if (datasets.isError) {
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

  const response = datasets.data
  if (response === undefined) {
    return null
  }

  if (response.data.length === 0) {
    return (
      <Text c="dimmed">
        {filtersActive ? "No datasets match your filters." : "No datasets yet."}
      </Text>
    )
  }

  const total = response.meta.pagination.total
  return (
    <Stack gap="md" style={datasets.isPlaceholderData ? { opacity: 0.6 } : undefined}>
      <Text size="sm" c="dimmed">
        {total === 1 ? "1 dataset" : `${total} datasets`}
      </Text>
      {response.data.map(record => (
        <DatasetRow key={record.id} record={record} />
      ))}
    </Stack>
  )
}
