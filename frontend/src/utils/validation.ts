import { datasetInputSchema, type DatasetInput } from '../api/schemas'

export type FieldErrors = Partial<Record<keyof DatasetInput, string>>

export type ParsedInput =
  { success: true; data: DatasetInput } | { success: false; errors: FieldErrors }

// One pass over the schema; each field keeps only its FIRST issue message.
// On success the parsed data is the trimmed input, ready to send.
export const parseDatasetInput = (values: DatasetInput): ParsedInput => {
  const parsed = datasetInputSchema.safeParse(values)
  if (parsed.success) {
    return { success: true, data: parsed.data }
  }
  const errors: FieldErrors = {}
  for (const issue of parsed.error.issues) {
    const field = issue.path[0]
    if (field === 'name' || field === 'owner' || field === 'description') {
      errors[field] ??= issue.message
    }
  }
  return { success: false, errors }
}

// Blur validation only needs the field messages, so it wraps the parse.
export const validateDatasetInput = (values: DatasetInput): FieldErrors => {
  const result = parseDatasetInput(values)
  return result.success ? {} : result.errors
}
