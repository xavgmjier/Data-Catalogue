// The stateful mock database behind the MSW handlers. It mirrors the real
// API's behaviour: the three seeds, sequential IDs that are never reused,
// newest-first listing, and the same filters and paging semantics.

import type { Dataset, DeletedDataset } from "../types"
import { curate } from "./curate"

interface ListMockOptions {
  tag?: string | null
  limit: number
  offset: number
}

let records: Dataset[] = []
let sequences: Record<string, number> = {}
let nextId = 1
let nextSequence = 0

export const resetMockDb = () => {
  records = []
  sequences = {}
  nextSequence = 0
  const seeds = createSeedRecords()
  for (const seed of seeds) {
    insert(seed)
  }
  nextId = Math.max(...seeds.map(seed => Number(seed.id))) + 1
}

const createSeedRecords = (): Dataset[] => {
  const now = Date.now()
  const createdAt = (secondsAgo: number) => new Date(now - secondsAgo * 1000).toISOString()
  return [
    {
      id: "3",
      name: "Employee Directory",
      owner: "HR Team",
      description:
        "List of current employees with name, department, role, and office location. Updated weekly.",
      tags: ["HR", "PII", "employees", "weekly"],
      summary:
        "A weekly-refreshed directory of employees including role, department, and location.",
      created_at: createdAt(3),
    },
    {
      id: "2",
      name: "Product Inventory",
      owner: "Operations Team",
      description:
        "Snapshot of warehouse stock levels by SKU, including product name, quantity on hand, and reorder threshold.",
      tags: ["inventory", "operations", "warehouse"],
      summary: "A warehouse snapshot tracking stock levels and reorder thresholds per product SKU.",
      created_at: createdAt(2),
    },
    {
      id: "1",
      name: "Customer Transactions",
      owner: "Finance Team",
      description:
        "Contains daily transaction records including transaction ID, customer ID, amount, currency, and timestamp.",
      tags: ["finance", "transactions", "PII", "daily"],
      summary:
        "A daily feed of customer transaction records covering amounts, currencies, and timestamps.",
      created_at: createdAt(1),
    },
  ]
}

const insert = (record: Dataset) => {
  records.push(record)
  sequences[record.id] = nextSequence
  nextSequence += 1
}

export const addMockDataset = (input: {
  name: string
  owner: string
  description: string
}): Dataset => {
  const [tags, summary] = curate(input.name, input.description)
  const record: Dataset = {
    id: String(nextId),
    ...input,
    tags,
    summary,
    created_at: new Date().toISOString(),
  }
  nextId += 1
  insert(record)
  return record
}

// Adds `count` numbered datasets on top of whatever the database holds, so
// tests can fill several pages. The names use the id that will be assigned.
export const addMockDatasets = (count: number): Dataset[] => {
  const added: Dataset[] = []
  for (let index = 0; index < count; index += 1) {
    added.push(
      addMockDataset({
        name: `Mock dataset ${nextId}`,
        owner: "Test Team",
        description: "A dataset added by the tests to fill the pages.",
      }),
    )
  }
  return added
}

export const deleteMockDataset = (id: string): DeletedDataset | null => {
  const record = records.find(existing => existing.id === id)
  if (record === undefined) {
    return null
  }
  records = records.filter(existing => existing.id !== id)
  delete sequences[id]
  return { id: record.id, name: record.name }
}

export const listMockDatasets = (
  options: ListMockOptions,
): { records: Dataset[]; total: number } => {
  const tagFilter = normaliseFilter(options.tag)
  const matches = records.filter(record => matchesFilters(record, tagFilter))
  matches.sort((left, right) => {
    if (left.created_at !== right.created_at) {
      return right.created_at.localeCompare(left.created_at)
    }
    return sequences[right.id] - sequences[left.id]
  })
  return {
    records: matches.slice(options.offset, options.offset + options.limit),
    total: matches.length,
  }
}

const normaliseFilter = (value: string | null | undefined): string | null => {
  if (value === null || value === undefined) {
    return null
  }
  const trimmed = value.trim().toLowerCase()
  return trimmed === "" ? null : trimmed
}

const matchesFilters = (record: Dataset, tag: string | null): boolean => {
  if (tag !== null && !record.tags.some(existing => existing.toLowerCase() === tag)) {
    return false
  }
  return true
}

resetMockDb()
