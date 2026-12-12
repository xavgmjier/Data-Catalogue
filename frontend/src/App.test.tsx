import { screen } from "@testing-library/react"
import { App } from "./App"
import { renderWithProviders } from "./test/renderWithProviders"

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
})
