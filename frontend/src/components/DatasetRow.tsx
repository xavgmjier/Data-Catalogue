import { Badge, Group, Paper, Stack, Text } from "@mantine/core"
import type { Dataset } from "../types"

interface DatasetRowProps {
  record: Dataset
  onTagClick?: (tag: string) => void
}

const formatDate = (value: string): string => new Date(value).toLocaleDateString()

export const DatasetRow = ({ record, onTagClick }: DatasetRowProps) => (
  <Paper shadow="xs" p="md" withBorder>
    <Stack gap="xs">
      <Group justify="space-between" wrap="nowrap">
        <Group gap="sm" wrap="nowrap">
          <Text fw={700}>{record.name}</Text>
          <Text size="sm" c="dimmed">
            {record.owner}
          </Text>
        </Group>
        <Text size="xs" c="dimmed">
          {formatDate(record.created_at)}
        </Text>
      </Group>
      <Text size="sm">{record.summary}</Text>
      <Group gap="xs">
        {record.tags.map(tag => (
          <Badge
            key={tag}
            component="button"
            type="button"
            variant="light"
            style={{ cursor: "pointer" }}
            onClick={() => onTagClick?.(tag)}
          >
            {tag}
          </Badge>
        ))}
      </Group>
    </Stack>
  </Paper>
)
