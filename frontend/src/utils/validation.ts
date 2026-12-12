import type { DatasetInput } from "../types"

export type FieldErrors = Partial<Record<keyof DatasetInput, string>>

const FIELD_LIMITS: Record<keyof DatasetInput, number> = {
  name: 100,
  owner: 100,
  description: 1000,
}

const fieldLabel = (field: keyof DatasetInput): string =>
  `${field.charAt(0).toUpperCase()}${field.slice(1)}`

export const validateDatasetInput = (values: DatasetInput): FieldErrors => {
  const errors: FieldErrors = {}
  for (const field of ["name", "owner", "description"] as const) {
    const trimmed = values[field].trim()
    if (trimmed === "") {
      errors[field] = `${fieldLabel(field)} is required`
    } else if (trimmed.length > FIELD_LIMITS[field]) {
      errors[field] = `${fieldLabel(field)} must be at most ${FIELD_LIMITS[field]} characters`
    }
  }
  return errors
}
