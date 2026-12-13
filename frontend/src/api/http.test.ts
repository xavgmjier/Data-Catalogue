import { http, HttpResponse } from "msw"
import { server } from "../mocks/server"
import { request } from "./http"
import { listResponseSchema } from "./schemas"

describe("request", () => {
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

    await expect(request("/v1/datasets", listResponseSchema)).rejects.toMatchObject({
      name: "ApiError",
      message: "Validation failed",
      status: 400,
      code: "validation_error",
      fieldErrors: { name: "Name is required" },
    })
  })

  it("uses the unknown error body when the error body cannot be parsed", async () => {
    server.use(
      http.get("/v1/datasets", () => new HttpResponse("Internal Server Error", { status: 500 })),
    )

    await expect(request("/v1/datasets", listResponseSchema)).rejects.toMatchObject({
      status: 500,
      code: "unknown_error",
      message: "Unexpected response from the server",
    })
  })

  it("maps a network failure to a network_error", async () => {
    server.use(http.get("/v1/datasets", () => HttpResponse.error()))

    await expect(request("/v1/datasets", listResponseSchema)).rejects.toMatchObject({
      status: 0,
      code: "network_error",
    })
  })

  it("rejects a 200 response with the wrong shape as an invalid_response", async () => {
    server.use(http.get("/v1/datasets", () => HttpResponse.json({ data: "oops" }, { status: 200 })))

    await expect(request("/v1/datasets", listResponseSchema)).rejects.toMatchObject({
      name: "ApiError",
      status: 200,
      code: "invalid_response",
      message: "Unexpected response from the server",
    })
  })
})
