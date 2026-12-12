// The MSW handlers for the dataset API, answering with the same envelopes,
// status codes and error messages as the real server. Tests override single
// handlers with server.use(...) to simulate 400, 429 or 500 responses.

import { http, HttpResponse } from "msw"
import { addMockDataset, deleteMockDataset, listMockDatasets } from "./db"

const DEFAULT_PAGE_SIZE = 50
const MAX_PAGE_SIZE = 100

const FIELD_LIMITS: [string, number][] = [
  ["name", 100],
  ["owner", 100],
  ["description", 1000],
]

export const handlers = [
  http.get("/v1/datasets", ({ request }) => {
    const url = new URL(request.url)
    const errors: Record<string, string> = {}
    const limit = readLimit(url.searchParams.get("limit"), errors)
    const offset = readOffset(url.searchParams.get("offset"), errors)
    if (Object.keys(errors).length > 0) {
      return HttpResponse.json(
        { code: "validation_error", message: "Validation failed", errors },
        { status: 400 },
      )
    }
    const { records, total } = listMockDatasets({
      q: url.searchParams.get("q"),
      tag: url.searchParams.get("tag"),
      limit,
      offset,
    })
    return HttpResponse.json({
      data: records,
      meta: { pagination: { total, limit, offset } },
    })
  }),

  http.post("/v1/datasets", async ({ request }) => {
    const body = await readBody(request)
    if (body === null) {
      return HttpResponse.json(
        { code: "validation_error", message: "Request body must be a valid JSON object" },
        { status: 400 },
      )
    }
    const errors: Record<string, string> = {}
    for (const [field, maxLength] of FIELD_LIMITS) {
      const message = fieldMessage(body[field], field, maxLength)
      if (message !== null) {
        errors[field] = message
      }
    }
    if (Object.keys(errors).length > 0) {
      return HttpResponse.json(
        { code: "validation_error", message: "Validation failed", errors },
        { status: 400 },
      )
    }
    const dataset = addMockDataset({
      name: String(body.name).trim(),
      owner: String(body.owner).trim(),
      description: String(body.description).trim(),
    })
    return HttpResponse.json({ data: dataset }, { status: 201 })
  }),

  http.delete("/v1/datasets/:id", ({ params }) => {
    const deleted = deleteMockDataset(String(params.id))
    if (deleted === null) {
      return HttpResponse.json({ code: "not_found", message: "Dataset not found" }, { status: 404 })
    }
    return HttpResponse.json({ data: deleted })
  }),
]

const readLimit = (param: string | null, errors: Record<string, string>): number => {
  if (param === null || param === "") {
    return DEFAULT_PAGE_SIZE
  }
  const parsed = Number(param)
  if (!Number.isInteger(parsed) || parsed < 1 || parsed > MAX_PAGE_SIZE) {
    errors.limit = `Limit must be a whole number between 1 and ${MAX_PAGE_SIZE}`
    return DEFAULT_PAGE_SIZE
  }
  return parsed
}

const readOffset = (param: string | null, errors: Record<string, string>): number => {
  if (param === null || param === "") {
    return 0
  }
  const parsed = Number(param)
  if (!Number.isInteger(parsed) || parsed < 0) {
    errors.offset = "Offset must be a whole number of 0 or more"
    return 0
  }
  return parsed
}

const readBody = async (request: Request): Promise<Record<string, unknown> | null> => {
  try {
    const parsed: unknown = await request.json()
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      return null
    }
    return parsed as Record<string, unknown>
  } catch {
    return null
  }
}

const fieldMessage = (value: unknown, field: string, maxLength: number): string | null => {
  const label = fieldLabel(field)
  if (value === undefined || value === null) {
    return `${label} is required`
  }
  if (typeof value !== "string") {
    return `${label} is invalid`
  }
  const trimmed = value.trim()
  if (trimmed === "") {
    return `${label} is required`
  }
  if (trimmed.length > maxLength) {
    return `${label} must be at most ${maxLength} characters`
  }
  return null
}

const fieldLabel = (field: string): string => `${field.charAt(0).toUpperCase()}${field.slice(1)}`
