import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw"
import { App } from "./App"
import { addMockDatasets, deleteMockDataset } from "./mocks/db"
import { server } from "./mocks/server"
import { renderWithProviders } from "./test/renderWithProviders"

type User = ReturnType<typeof userEvent.setup>

const TEST_PAYLOAD = {
  name: "Trade Confirmations",
  owner: "Middle Office",
  description:
    "Daily export of confirmed trades including instrument type, counterparty, notional value, and settlement date.",
}

const fillForm = async (user: User) => {
  await user.type(screen.getByLabelText("Name"), TEST_PAYLOAD.name)
  await user.type(screen.getByLabelText("Owner"), TEST_PAYLOAD.owner)
  await user.type(screen.getByLabelText("Description"), TEST_PAYLOAD.description)
}

describe("App", () => {
  it("renders the page title", () => {
    renderWithProviders(<App />)

    expect(screen.getByRole("heading", { name: "Data Catalogue" })).toBeInTheDocument()
  })

  it("loads the seeded datasets newest-first", async () => {
    renderWithProviders(<App />)

    const first = await screen.findByText("Customer Transactions")
    const second = screen.getByText("Product Inventory")
    const third = screen.getByText("Employee Directory")

    expect(first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(second.compareDocumentPosition(third) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(screen.getByText("3 datasets")).toBeInTheDocument()
  })

  it("shows inline validation messages without sending a request", async () => {
    const user = userEvent.setup()
    let createRequests = 0
    server.use(
      http.post("/v1/datasets", () => {
        createRequests += 1
        return HttpResponse.json({}, { status: 201 })
      }),
    )
    renderWithProviders(<App />)

    await user.click(screen.getByRole("button", { name: "Add dataset" }))

    expect(screen.getByText("Name is required")).toBeInTheDocument()
    expect(screen.getByText("Owner is required")).toBeInTheDocument()
    expect(screen.getByText("Description is required")).toBeInTheDocument()
    expect(createRequests).toBe(0)
  })

  it("shows server field errors under the matching inputs", async () => {
    const user = userEvent.setup()
    server.use(
      http.post("/v1/datasets", () =>
        HttpResponse.json(
          {
            code: "validation_error",
            message: "Validation failed",
            errors: { name: "Name is already taken" },
          },
          { status: 400 },
        ),
      ),
    )
    renderWithProviders(<App />)

    await fillForm(user)
    await user.click(screen.getByRole("button", { name: "Add dataset" }))

    const errorMessage = await screen.findByText("Name is already taken")
    expect(screen.getByLabelText("Name")).toHaveAttribute("aria-invalid", "true")
    expect(screen.getByLabelText("Owner")).not.toHaveAttribute("aria-invalid", "true")
    expect(errorMessage.parentElement).toContainElement(screen.getByLabelText("Name"))
  })

  it("shows an alert when a 400 has no field errors", async () => {
    const user = userEvent.setup()
    server.use(
      http.post("/v1/datasets", () =>
        HttpResponse.json(
          { code: "validation_error", message: "Request body must be a valid JSON object" },
          { status: 400 },
        ),
      ),
    )
    renderWithProviders(<App />)

    await fillForm(user)
    await user.click(screen.getByRole("button", { name: "Add dataset" }))

    expect(await screen.findByText("Request body must be a valid JSON object")).toBeInTheDocument()
  })

  it("adds a dataset, shows a notification and clears the form", async () => {
    const user = userEvent.setup()
    renderWithProviders(<App />)

    await screen.findByText("Customer Transactions")
    await fillForm(user)
    await user.click(screen.getByRole("button", { name: "Add dataset" }))

    expect(await screen.findByText("Trade Confirmations")).toBeInTheDocument()
    expect(screen.getByText("4 datasets")).toBeInTheDocument()
    expect(screen.getByText("trading")).toBeInTheDocument()
    expect(screen.getByText("settlements")).toBeInTheDocument()
    expect(
      screen.getByText(
        "Daily export of confirmed trades including instrument type, counterparty, notional value, and settlement date.",
      ),
    ).toBeInTheDocument()
    expect(await screen.findByText("Dataset added")).toBeInTheDocument()
    expect(screen.getByLabelText("Name")).toHaveValue("")
  })

  it("deletes a dataset after confirmation", async () => {
    const user = userEvent.setup()
    renderWithProviders(<App />)

    await screen.findByText("Customer Transactions")
    await user.click(screen.getByRole("button", { name: "Delete Customer Transactions" }))

    expect(screen.getByText('Delete "Customer Transactions"?')).toBeInTheDocument()

    await user.click(screen.getByRole("button", { name: "Delete" }))

    expect(await screen.findByText("2 datasets")).toBeInTheDocument()
    expect(screen.queryByText("Customer Transactions")).not.toBeInTheDocument()
    expect(await screen.findByText('Dataset "Customer Transactions" deleted')).toBeInTheDocument()
  })

  it("keeps the dataset when the confirmation is cancelled", async () => {
    const user = userEvent.setup()
    renderWithProviders(<App />)

    await screen.findByText("Customer Transactions")
    await user.click(screen.getByRole("button", { name: "Delete Customer Transactions" }))
    await user.click(screen.getByRole("button", { name: "Cancel" }))

    expect(screen.getByText("Customer Transactions")).toBeInTheDocument()
    expect(screen.getByText("3 datasets")).toBeInTheDocument()
    expect(screen.queryByText('Delete "Customer Transactions"?')).not.toBeInTheDocument()
  })

  it("handles deleting a dataset that was already removed", async () => {
    const user = userEvent.setup()
    server.use(
      http.delete("/v1/datasets/:id", () =>
        HttpResponse.json({ code: "not_found", message: "Dataset not found" }, { status: 404 }),
      ),
    )
    renderWithProviders(<App />)

    await screen.findByText("Customer Transactions")
    await user.click(screen.getByRole("button", { name: "Delete Customer Transactions" }))
    await user.click(screen.getByRole("button", { name: "Delete" }))

    expect(await screen.findByText("That dataset was already removed.")).toBeInTheDocument()
    expect(screen.getByText("Customer Transactions")).toBeInTheDocument()
    expect(screen.getByText("3 datasets")).toBeInTheDocument()
  })

  it("filters the list by a tag and clears the filter again", async () => {
    const user = userEvent.setup()
    renderWithProviders(<App />)

    await screen.findByText("Customer Transactions")
    await user.click(screen.getAllByRole("button", { name: "Filter by tag PII" })[0])

    expect(await screen.findByText("2 datasets")).toBeInTheDocument()
    expect(screen.getByText("Filtering by tag:")).toBeInTheDocument()
    expect(screen.queryByText("Product Inventory")).not.toBeInTheDocument()

    await user.click(screen.getByRole("button", { name: "Clear tag filter" }))

    expect(await screen.findByText("3 datasets")).toBeInTheDocument()
    expect(screen.getByText("Product Inventory")).toBeInTheDocument()
    expect(screen.queryByText("Filtering by tag:")).not.toBeInTheDocument()
  })

  it("shows ten datasets per page", async () => {
    const user = userEvent.setup()
    addMockDatasets(12)
    renderWithProviders(<App />)

    expect(await screen.findAllByText(/^Mock dataset \d+$/)).toHaveLength(10)
    expect(screen.getByText("15 datasets")).toBeInTheDocument()

    await user.click(screen.getByRole("button", { name: "2" }))

    expect(await screen.findAllByText(/^Mock dataset \d+$/)).toHaveLength(2)
    expect(screen.getByText("Customer Transactions")).toBeInTheDocument()
    expect(screen.getByText("15 datasets")).toBeInTheDocument()
  })

  it("hides the pagination control when everything fits on one page", async () => {
    renderWithProviders(<App />)

    await screen.findByText("Customer Transactions")

    expect(screen.getByText("3 datasets")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "2" })).not.toBeInTheDocument()
  })

  it("clears the tag filter when a dataset is created", async () => {
    const user = userEvent.setup()
    renderWithProviders(<App />)

    await screen.findByText("Customer Transactions")
    await user.click(screen.getAllByRole("button", { name: "Filter by tag PII" })[0])
    expect(await screen.findByText("2 datasets")).toBeInTheDocument()
    expect(screen.queryByText("Product Inventory")).not.toBeInTheDocument()

    await fillForm(user)
    await user.click(screen.getByRole("button", { name: "Add dataset" }))

    expect(await screen.findByText("Trade Confirmations")).toBeInTheDocument()
    expect(screen.getByText("4 datasets")).toBeInTheDocument()
    expect(screen.getByText("Product Inventory")).toBeInTheDocument()
    expect(screen.queryByText("Filtering by tag:")).not.toBeInTheDocument()
  })

  it("moves back to the last page when the page disappears", async () => {
    const user = userEvent.setup()
    addMockDatasets(12)
    for (const id of ["12", "13", "14", "15"]) {
      deleteMockDataset(id)
    }
    renderWithProviders(<App />)

    expect(await screen.findByText("11 datasets")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "2" }))
    await screen.findByText("Employee Directory")
    expect(screen.queryByText(/^Mock dataset \d+$/)).not.toBeInTheDocument()

    await user.click(screen.getByRole("button", { name: "Delete Employee Directory" }))
    await user.click(screen.getByRole("button", { name: "Delete" }))

    expect(await screen.findByText("10 datasets")).toBeInTheDocument()
    expect(screen.getAllByText(/^Mock dataset \d+$/)).toHaveLength(8)
    expect(screen.getByText("Customer Transactions")).toBeInTheDocument()
    expect(screen.getByText("Product Inventory")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "2" })).not.toBeInTheDocument()
  })
})
