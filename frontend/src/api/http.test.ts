import { http, HttpResponse } from "msw"
import { server } from "../mocks/server"
import { request } from "./http"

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

    await expect(request("/v1/datasets")).rejects.toMatchObject({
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

    await expect(request("/v1/datasets")).rejects.toMatchObject({
      status: 500,
      code: "unknown_error",
      message: "Unexpected response from the server",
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
