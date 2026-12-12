import "@testing-library/jest-dom/vitest"
import { afterAll, afterEach, beforeAll } from "vitest"
import { resetMockDb } from "../mocks/db"
import { server } from "../mocks/server"

beforeAll(() => server.listen({ onUnhandledRequest: "error" }))

afterEach(() => {
  server.resetHandlers()
  resetMockDb()
})

afterAll(() => server.close())

// jsdom does not implement these browser APIs, and Mantine calls them while rendering.
Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  }),
})

Object.defineProperty(window, "ResizeObserver", {
  writable: true,
  // A function expression rather than an arrow: Mantine calls `new ResizeObserver()`.
  value: function () {
    return { observe: () => {}, unobserve: () => {}, disconnect: () => {} }
  },
})

Element.prototype.scrollIntoView = () => {}
