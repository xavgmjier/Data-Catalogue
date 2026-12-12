import { MantineProvider } from "@mantine/core"
import { Notifications } from "@mantine/notifications"
import { QueryClientProvider } from "@tanstack/react-query"
import { render } from "@testing-library/react"
import type { ReactNode } from "react"
import { createQueryClient } from "../utils/queryClient"

export const renderWithProviders = (ui: ReactNode) => {
  const queryClient = createQueryClient({ retry: false })

  return render(
    <QueryClientProvider client={queryClient}>
      <MantineProvider env="test">
        <Notifications />
        {ui}
      </MantineProvider>
    </QueryClientProvider>,
  )
}
