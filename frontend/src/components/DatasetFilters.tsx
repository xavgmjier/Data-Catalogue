import { Group, Pill, Text } from "@mantine/core"

interface DatasetFiltersProps {
  tag: string | null
  onClearTag: () => void
}

// The active tag filter; renders nothing while no tag is selected.
export const DatasetFilters = ({ tag, onClearTag }: DatasetFiltersProps) => {
  if (tag === null) {
    return null
  }
  return (
    <Group gap="xs">
      <Text size="sm" c="dimmed">
        Filtering by tag:
      </Text>
      <Pill
        withRemoveButton
        onRemove={onClearTag}
        removeButtonProps={{ "aria-hidden": false, "aria-label": "Clear tag filter" }}
      >
        {tag}
      </Pill>
    </Group>
  )
}
