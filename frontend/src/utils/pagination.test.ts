import { describe, expect, it } from "vitest"
import { PAGE_SIZE, getTotalPages } from "./pagination"

describe("getTotalPages", () => {
  it("always returns at least one page", () => {
    expect(getTotalPages(0)).toBe(1)
  })

  it("returns one page up to a full page of items", () => {
    expect(getTotalPages(1)).toBe(1)
    expect(getTotalPages(PAGE_SIZE)).toBe(1)
  })

  it("returns an extra page for every partial page beyond the first", () => {
    expect(getTotalPages(PAGE_SIZE + 1)).toBe(2)
    expect(getTotalPages(25)).toBe(3)
  })
})
