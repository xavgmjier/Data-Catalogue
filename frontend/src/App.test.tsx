import { screen } from "@testing-library/react"
import { App } from "./App"
import { renderWithProviders } from "./test/renderWithProviders"

describe("App", () => {
  it("renders the page title", () => {
    renderWithProviders(<App />)

    expect(screen.getByRole("heading", { name: "Data Catalogue" })).toBeInTheDocument()
  })
})
