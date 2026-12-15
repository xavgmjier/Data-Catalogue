import { ActionIcon, Badge, Button, Group, Paper, Popover, Stack, Text } from '@mantine/core'
import { useState } from 'react'
import { useDeleteDataset } from '../hooks/useDeleteDataset'
import type { Dataset } from '../api/schemas'

interface DatasetRowProps {
  record: Dataset
  onTagClick: (tag: string) => void
}

const formatDate = (value: string): string => new Date(value).toLocaleDateString()

export const DatasetRow = ({ record, onTagClick }: DatasetRowProps) => {
  const [confirmOpen, setConfirmOpen] = useState(false)
  const deleteDataset = useDeleteDataset()

  const closeConfirm = () => setConfirmOpen(false)

  const toggleConfirm = () => setConfirmOpen((previous) => !previous)

  const requestDelete = () => {
    closeConfirm()
    deleteDataset.mutate({ id: record.id, name: record.name })
  }

  return (
    <Paper shadow="xs" p="md" withBorder>
      <Stack gap="xs">
        <Group justify="space-between" wrap="nowrap">
          <Group gap="sm" wrap="nowrap">
            <Text fw={700}>{record.name}</Text>
            <Text size="sm" c="dimmed">
              {record.owner}
            </Text>
          </Group>
          <Group gap="xs" wrap="nowrap">
            <Text size="xs" c="dimmed">
              {formatDate(record.created_at)}
            </Text>
            <Popover opened={confirmOpen} onChange={setConfirmOpen}>
              <Popover.Target>
                <ActionIcon
                  color="red"
                  variant="subtle"
                  aria-label={`Delete ${record.name}`}
                  loading={deleteDataset.isPending}
                  onClick={toggleConfirm}
                >
                  ✕
                </ActionIcon>
              </Popover.Target>
              <Popover.Dropdown>
                <Stack gap="xs">
                  <Text size="sm">Delete "{record.name}"?</Text>
                  <Group gap="xs" justify="flex-end">
                    <Button size="xs" variant="default" onClick={closeConfirm}>
                      Cancel
                    </Button>
                    <Button size="xs" color="red" onClick={requestDelete}>
                      Delete
                    </Button>
                  </Group>
                </Stack>
              </Popover.Dropdown>
            </Popover>
          </Group>
        </Group>
        <Text size="sm">{record.summary}</Text>
        <Group gap="xs">
          {record.tags.map((tag) => (
            <Badge
              key={tag}
              component="button"
              type="button"
              variant="light"
              style={{ cursor: 'pointer' }}
              aria-label={`Filter by tag ${tag}`}
              onClick={() => onTagClick(tag)}
            >
              {tag}
            </Badge>
          ))}
        </Group>
      </Stack>
    </Paper>
  )
}
