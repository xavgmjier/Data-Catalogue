import { datasetInputSchema } from "../api/schemas"
import type { DatasetInput } from "../types"

export type FieldErrors = Partial<Record<keyof DatasetInput, string>>

// One pass over the schema; each field keeps only its FIRST issue message.
export const validateDatasetInput = (values: DatasetInput): FieldErrors => {
  const parsed = datasetInputSchema.safeParse(values)
  if (parsed.success) {
    return {}
  }
  const errors: FieldErrors = {}
  for (const issue of parsed.error.issues) {
    const field = issue.path[0]
    if (field === "name" || field === "owner" || field === "description") {
      errors[field] ??= issue.message
    }
  }
  return errors
}
