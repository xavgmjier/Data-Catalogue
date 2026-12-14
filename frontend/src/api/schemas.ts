// The Zod schemas for the dataset API's bodies: one schema per envelope,
// plus the form input. Types come from the schemas with z.infer, so the
// shapes stay in one place. Unknown keys are stripped, never rejected.

import { z } from 'zod'

export const datasetSchema = z.object({
  id: z.string(),
  name: z.string(),
  owner: z.string(),
  description: z.string(),
  tags: z.array(z.string()),
  summary: z.string(),
  created_at: z.string(),
})

export const deletedDatasetSchema = z.object({
  id: z.string(),
  name: z.string(),
})

export const listResponseSchema = z.object({
  data: z.array(datasetSchema),
  meta: z.object({
    pagination: z.object({
      total: z.number().int(),
      limit: z.number().int(),
      offset: z.number().int(),
    }),
  }),
})

export const createResponseSchema = z.object({
  data: datasetSchema,
})

export const deleteResponseSchema = z.object({
  data: deletedDatasetSchema,
})

export const apiErrorBodySchema = z.object({
  code: z.string(),
  message: z.string(),
  errors: z.record(z.string(), z.string()).optional(),
})

export const datasetInputSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, 'Name is required')
    .max(100, 'Name must be at most 100 characters'),
  owner: z
    .string()
    .trim()
    .min(1, 'Owner is required')
    .max(100, 'Owner must be at most 100 characters'),
  description: z
    .string()
    .trim()
    .min(1, 'Description is required')
    .max(1000, 'Description must be at most 1000 characters'),
})

export type Dataset = z.infer<typeof datasetSchema>
export type DeletedDataset = z.infer<typeof deletedDatasetSchema>
export type ListResponse = z.infer<typeof listResponseSchema>
export type ApiErrorBody = z.infer<typeof apiErrorBodySchema>
export type DatasetInput = z.infer<typeof datasetInputSchema>
