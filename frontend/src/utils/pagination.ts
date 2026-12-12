// Page size and page arithmetic for the dataset list.

export const PAGE_SIZE = 10

// One page for an empty list, then one page per chunk of PAGE_SIZE items.
export const getTotalPages = (total: number): number => Math.max(1, Math.ceil(total / PAGE_SIZE))
