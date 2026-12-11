import "@testing-library/jest-dom/vitest"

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
