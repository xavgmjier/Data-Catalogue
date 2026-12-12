import { Box, Container, Stack, Title } from "@mantine/core"
import { useState } from "react"
import { DatasetForm } from "./components/DatasetForm"
import { DatasetFilters } from "./components/DatasetFilters"
import { DatasetList } from "./components/DatasetList"
import { PAGE_SIZE } from "./utils/pagination"

export const App = () => {
  const [tag, setTag] = useState<string | null>(null)
  const [page, setPage] = useState(1)

  const applyTagFilter = (nextTag: string) => {
    setTag(nextTag)
    setPage(1)
  }

  const clearTagFilter = () => {
    setTag(null)
    setPage(1)
  }

  // A new dataset is newest first, so it lands on page 1; clearing the tag
  // filter makes sure the user sees it.
  const handleCreated = () => {
    setTag(null)
    setPage(1)
  }

  return (
    <Box style={{ minHeight: "100vh", background: "var(--mantine-color-gray-1)" }}>
      <Container size="md" py="xl">
        <Stack gap="lg">
          <Title order={1}>Data Catalogue</Title>
          <DatasetForm onCreated={handleCreated} />
          <DatasetFilters tag={tag} onClearTag={clearTagFilter} />
          <DatasetList
            params={{ tag, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE }}
            page={page}
            onPageChange={setPage}
            onTagClick={applyTagFilter}
          />
        </Stack>
      </Container>
    </Box>
  )
}
