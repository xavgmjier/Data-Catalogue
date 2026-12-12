import { validateDatasetInput } from "./validation"

describe("validateDatasetInput", () => {
  it("accepts a valid input", () => {
    expect(
      validateDatasetInput({
        name: "Trade Confirmations",
        owner: "Middle Office",
        description: "Daily export of confirmed trades.",
      }),
    ).toEqual({})
  })

  it("requires every field after trimming", () => {
    expect(validateDatasetInput({ name: "   ", owner: "", description: " \t " })).toEqual({
      name: "Name is required",
      owner: "Owner is required",
      description: "Description is required",
    })
  })

  it("enforces the same length limits as the server", () => {
    const values = {
      name: "a".repeat(101),
      owner: "b".repeat(101),
      description: "c".repeat(1001),
    }

    expect(validateDatasetInput(values)).toEqual({
      name: "Name must be at most 100 characters",
      owner: "Owner must be at most 100 characters",
      description: "Description must be at most 1000 characters",
    })
  })

  it("accepts values exactly at the limits", () => {
    const values = {
      name: `   ${"a".repeat(100)}   `,
      owner: "b".repeat(100),
      description: "c".repeat(1000),
    }

    expect(validateDatasetInput(values)).toEqual({})
  })
})
