import { Alert, Button, Paper, Stack, TextInput, Textarea } from "@mantine/core"
import { useState } from "react"
import type { FormEvent } from "react"
import { isApiError } from "../api/http"
import { useCreateDataset } from "../hooks/useCreateDataset"
import type { DatasetInput } from "../types"
import { getFieldErrors } from "../utils/errorMapping"
import { notifyError } from "../utils/notify"
import { validateDatasetInput } from "../utils/validation"

const EMPTY_FORM: DatasetInput = { name: "", owner: "", description: "" }

type Field = keyof DatasetInput
type FormErrors = Partial<Record<Field, string>>

interface DatasetFormProps {
  onCreated: () => void
}

export const DatasetForm = ({ onCreated }: DatasetFormProps) => {
  const [form, setForm] = useState<DatasetInput>(EMPTY_FORM)
  const [errors, setErrors] = useState<FormErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const createDataset = useCreateDataset()

  const setFieldError = (field: Field, message: string | undefined) => {
    setErrors(previous => {
      const next = { ...previous }
      if (message === undefined) {
        delete next[field]
      } else {
        next[field] = message
      }
      return next
    })
  }

  const setFieldValue = (field: Field, value: string) => {
    setForm(previous => ({ ...previous, [field]: value }))
    setFieldError(field, undefined)
    setFormError(null)
  }

  const validateField = (field: Field) => () => {
    setFieldError(field, validateDatasetInput(form)[field])
  }

  const handleCreateError = (error: unknown) => {
    if (!isApiError(error)) {
      notifyError()
      return
    }
    if (error.status === 400) {
      const fieldErrors = getFieldErrors(error)
      if (Object.keys(fieldErrors).length === 0) {
        setFormError(error.message)
      } else {
        setErrors(fieldErrors as FormErrors)
      }
      return
    }
    notifyError()
  }

  const submitDataset = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const fieldErrors = validateDatasetInput(form)
    setErrors(fieldErrors)
    if (Object.keys(fieldErrors).length > 0) {
      return
    }
    setFormError(null)
    try {
      await createDataset.mutateAsync(form)
      setForm(EMPTY_FORM)
      setErrors({})
      onCreated()
    } catch (error) {
      handleCreateError(error)
    }
  }

  return (
    <Paper shadow="xs" p="md" withBorder>
      <form onSubmit={submitDataset}>
        <Stack gap="sm">
          <TextInput
            label="Name"
            value={form.name}
            error={errors.name}
            onChange={event => setFieldValue("name", event.currentTarget.value)}
            onBlur={validateField("name")}
          />
          <TextInput
            label="Owner"
            value={form.owner}
            error={errors.owner}
            onChange={event => setFieldValue("owner", event.currentTarget.value)}
            onBlur={validateField("owner")}
          />
          <Textarea
            label="Description"
            value={form.description}
            error={errors.description}
            onChange={event => setFieldValue("description", event.currentTarget.value)}
            onBlur={validateField("description")}
          />
          {formError !== null && <Alert color="red">{formError}</Alert>}
          <Button type="submit" disabled={createDataset.isPending}>
            {createDataset.isPending ? "Saving..." : "Add dataset"}
          </Button>
        </Stack>
      </form>
    </Paper>
  )
}
