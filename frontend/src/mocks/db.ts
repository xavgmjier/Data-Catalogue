// The mock database behind the MSW handlers: a small stand-in for the backend,
// not a copy of it. New records go to the front; ids count up and are never reused.

import type { Dataset, DeletedDataset } from '../api/schemas'

// Curation is the backend's job, so the mock returns fixed values.
const FIXED_TAGS = ['trading', 'finance', 'settlements', 'daily']
const FIXED_SUMMARY = 'A daily export of confirmed trades.'

interface ListMockOptions {
  tag?: string | null
  limit: number
  offset: number
}

const SEEDS: Dataset[] = [
  {
    id: '1',
    name: 'Customer Transactions',
    owner: 'Finance Team',
    description:
      'Contains daily transaction records including transaction ID, customer ID, amount, currency, and timestamp.',
    tags: ['finance', 'transactions', 'PII', 'daily'],
    summary:
      'A daily feed of customer transaction records covering amounts, currencies, and timestamps.',
    created_at: '2026-12-10T09:00:00.000Z',
  },
  {
    id: '2',
    name: 'Product Inventory',
    owner: 'Operations Team',
    description:
      'Snapshot of warehouse stock levels by SKU, including product name, quantity on hand, and reorder threshold.',
    tags: ['inventory', 'operations', 'warehouse'],
    summary: 'A warehouse snapshot tracking stock levels and reorder thresholds per product SKU.',
    created_at: '2026-12-10T08:00:00.000Z',
  },
  {
    id: '3',
    name: 'Employee Directory',
    owner: 'HR Team',
    description:
      'List of current employees with name, department, role, and office location. Updated weekly.',
    tags: ['HR', 'PII', 'employees', 'weekly'],
    summary: 'A weekly-refreshed directory of employees including role, department, and location.',
    created_at: '2026-12-10T07:00:00.000Z',
  },
]

let records: Dataset[] = []
let nextId = 4

export const resetMockDb = () => {
  records = SEEDS.map((seed) => ({ ...seed }))
  nextId = 4
}

export const addMockDataset = (input: {
  name: string
  owner: string
  description: string
}): Dataset => {
  const record: Dataset = {
    id: String(nextId),
    ...input,
    tags: [...FIXED_TAGS],
    summary: FIXED_SUMMARY,
    created_at: new Date().toISOString(),
  }
  nextId += 1
  records.unshift(record)
  return record
}

// Adds `count` numbered datasets, so tests can fill several pages.
export const addMockDatasets = (count: number): Dataset[] => {
  const added: Dataset[] = []
  for (let index = 0; index < count; index += 1) {
    added.push(
      addMockDataset({
        name: `Mock dataset ${nextId}`,
        owner: 'Test Team',
        description: 'A dataset added by the tests to fill the pages.',
      }),
    )
  }
  return added
}

export const deleteMockDataset = (id: string): DeletedDataset | null => {
  const record = records.find((existing) => existing.id === id)
  if (record === undefined) {
    return null
  }
  records = records.filter((existing) => existing.id !== id)
  return { id: record.id, name: record.name }
}

export const listMockDatasets = (
  options: ListMockOptions,
): { records: Dataset[]; total: number } => {
  const tag = options.tag?.trim().toLowerCase() ?? null
  const matches =
    tag === null
      ? records
      : records.filter((record) => record.tags.some((existing) => existing.toLowerCase() === tag))
  return {
    records: matches.slice(options.offset, options.offset + options.limit),
    total: matches.length,
  }
}

resetMockDb()
