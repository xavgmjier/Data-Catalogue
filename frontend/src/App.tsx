import { Box, Container, Stack, Title } from "@mantine/core"
import { DatasetList } from "./components/DatasetList"

export const App = () => (
  <Box style={{ minHeight: "100vh", background: "var(--mantine-color-gray-1)" }}>
    <Container size="md" py="xl">
      <Stack gap="lg">
        <Title order={1}>Data Catalogue</Title>
        <DatasetList params={{ limit: 25, offset: 0 }} />
      </Stack>
    </Container>
  </Box>
)
