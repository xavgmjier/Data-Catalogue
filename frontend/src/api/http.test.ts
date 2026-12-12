import { http, HttpResponse } from "msw"
import { server } from "../mocks/server"
import { listDatasets } from "./datasets"
import { createApiError, isApiError, request } from "./http"

describe("request", () => {
  it("returns the parsed response body on success", async () => {
    const response = await listDatasets({ limit: 25, offset: 0 })

    expect(response.data).toHaveLength(3)
    expect(response.meta.pagination).toEqual({ total: 3, limit: 25, offset: 0 })
  })

  it("maps a non-2xx response with field errors to an ApiError", async () => {
    server.use(
      http.get("/v1/datasets", () =>
        HttpResponse.json(
          {
            code: "validation_error",
            message: "Validation failed",
            errors: { name: "Name is required" },
          },
          { status: 400 },
        ),
      ),
    )

    await expect(request("/v1/datasets")).rejects.toMatchObject({
      name: "ApiError",
      message: "Validation failed",
      status: 400,
      code: "validation_error",
      fieldErrors: { name: "Name is required" },
      retryAfter: null,
    })
  })

  it("reads Retry-After as a number of seconds", async () => {
    server.use(
      http.get("/v1/datasets", () =>
        HttpResponse.json(
          { code: "rate_limited", message: "Too many requests" },
          { status: 429, headers: { "Retry-After": "30" } },
        ),
      ),
    )

    await expect(request("/v1/datasets")).rejects.toMatchObject({
      status: 429,
      code: "rate_limited",
      retryAfter: 30,
    })
  })

  it("uses the unknown error body when the error body cannot be parsed", async () => {
    server.use(
      http.get("/v1/datasets", () => new HttpResponse("Internal Server Error", { status: 500 })),
    )

    await expect(request("/v1/datasets")).rejects.toMatchObject({
      status: 500,
      code: "unknown_error",
      message: "Unexpected response from the server",
      retryAfter: null,
    })
  })

  it("maps a network failure to a network_error", async () => {
    server.use(http.get("/v1/datasets", () => HttpResponse.error()))

    await expect(request("/v1/datasets")).rejects.toMatchObject({
      status: 0,
      code: "network_error",
    })
  })
})

describe("isApiError", () => {
  it("recognises only ApiErrors", () => {
    const apiError = createApiError(
      400,
      {
        code: "validation_error",
        message: "Validation failed",
        errors: { name: "Name is required" },
      },
      null,
    )

    expect(isApiError(apiError)).toBe(true)
    expect(isApiError(new Error("plain error"))).toBe(false)
    expect(isApiError("not an error")).toBe(false)
  })
})
