import { QueryClient } from "@tanstack/react-query"

export interface CreateQueryClientOptions {
  retry?: boolean
}

export const createQueryClient = (options: CreateQueryClientOptions = {}) =>
  new QueryClient({
    defaultOptions: {
      queries: {
        retry: options.retry,
      },
    },
  })
