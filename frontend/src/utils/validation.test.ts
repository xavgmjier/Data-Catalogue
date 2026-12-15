import { parseDatasetInput, validateDatasetInput } from './validation'

describe('validateDatasetInput', () => {
  it('requires every field after trimming', () => {
    expect(validateDatasetInput({ name: '   ', owner: '', description: ' \t ' })).toEqual({
      name: 'Name is required',
      owner: 'Owner is required',
      description: 'Description is required',
    })
  })

  it('enforces the same length limits as the server', () => {
    // Values exactly at the limits pass ...
    expect(
      validateDatasetInput({
        name: `   ${'a'.repeat(100)}   `,
        owner: 'b'.repeat(100),
        description: 'c'.repeat(1000),
      }),
    ).toEqual({})

    // ... and one character over fails, with the same messages as the server.
    expect(
      validateDatasetInput({
        name: 'a'.repeat(101),
        owner: 'b'.repeat(101),
        description: 'c'.repeat(1001),
      }),
    ).toEqual({
      name: 'Name must be at most 100 characters',
      owner: 'Owner must be at most 100 characters',
      description: 'Description must be at most 1000 characters',
    })
  })
})

describe('parseDatasetInput', () => {
  it('returns the trimmed values when the input is valid', () => {
    expect(
      parseDatasetInput({
        name: '  Trade Confirmations  ',
        owner: ' Middle Office ',
        description: '  Daily export.  ',
      }),
    ).toEqual({
      success: true,
      data: { name: 'Trade Confirmations', owner: 'Middle Office', description: 'Daily export.' },
    })
  })
})
