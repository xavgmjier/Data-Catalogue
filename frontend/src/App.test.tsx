import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { App } from './App'
import { addMockDatasets, deleteMockDataset } from './mocks/db'
import { server } from './mocks/server'
import { renderWithProviders } from './test/renderWithProviders'

type User = ReturnType<typeof userEvent.setup>

const TEST_PAYLOAD = {
  name: 'Trade Confirmations',
  owner: 'Middle Office',
  description:
    'Daily export of confirmed trades including instrument type, counterparty, notional value, and settlement date.',
}

const fillForm = async (user: User) => {
  await user.type(screen.getByLabelText('Name'), TEST_PAYLOAD.name)
  await user.type(screen.getByLabelText('Owner'), TEST_PAYLOAD.owner)
  await user.type(screen.getByLabelText('Description'), TEST_PAYLOAD.description)
}

describe('App', () => {
  it('loads the seeded datasets newest-first', async () => {
    renderWithProviders(<App />)

    const first = await screen.findByText('Customer Transactions')
    const second = screen.getByText('Product Inventory')
    const third = screen.getByText('Employee Directory')

    expect(first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(second.compareDocumentPosition(third) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(screen.getByText('3 datasets')).toBeInTheDocument()
    // With only the three seeds everything fits on one page: no pagination control.
    expect(screen.queryByRole('button', { name: '2' })).not.toBeInTheDocument()
  })

  it('shows inline validation messages without sending a request', async () => {
    const user = userEvent.setup()
    let createRequests = 0
    server.use(
      http.post('/v1/datasets', () => {
        createRequests += 1
        return HttpResponse.json({}, { status: 201 })
      }),
    )
    renderWithProviders(<App />)

    await user.click(screen.getByRole('button', { name: 'Add dataset' }))

    expect(screen.getByText('Name is required')).toBeInTheDocument()
    expect(screen.getByText('Owner is required')).toBeInTheDocument()
    expect(screen.getByText('Description is required')).toBeInTheDocument()
    expect(createRequests).toBe(0)
  })

  it('shows server field errors under the matching inputs', async () => {
    const user = userEvent.setup()
    server.use(
      http.post('/v1/datasets', () =>
        HttpResponse.json(
          {
            code: 'validation_error',
            message: 'Validation failed',
            errors: { name: 'Name is already taken' },
          },
          { status: 400 },
        ),
      ),
    )
    renderWithProviders(<App />)

    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Add dataset' }))

    const errorMessage = await screen.findByText('Name is already taken')
    expect(screen.getByLabelText('Name')).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByLabelText('Owner')).not.toHaveAttribute('aria-invalid', 'true')
    expect(errorMessage.parentElement).toContainElement(screen.getByLabelText('Name'))
  })

  it('shows the server message when a 400 has no matching field', async () => {
    const user = userEvent.setup()
    server.use(
      http.post('/v1/datasets', () =>
        HttpResponse.json(
          {
            code: 'validation_error',
            message: 'Validation failed',
            errors: { body: 'Unreadable request' },
          },
          { status: 400 },
        ),
      ),
    )
    renderWithProviders(<App />)

    await screen.findByText('Customer Transactions')
    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Add dataset' }))

    expect(await screen.findByText('Validation failed')).toBeInTheDocument()
  })

  it('adds a dataset, shows a notification and clears the form', async () => {
    const user = userEvent.setup()
    renderWithProviders(<App />)

    await screen.findByText('Customer Transactions')
    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Add dataset' }))

    expect(await screen.findByText('Trade Confirmations')).toBeInTheDocument()
    expect(screen.getByText('4 datasets')).toBeInTheDocument()
    // The mock returns fixed tags and summary: no curation in the frontend.
    expect(screen.getByText('trading')).toBeInTheDocument()
    expect(screen.getByText('settlements')).toBeInTheDocument()
    expect(screen.getByText('A daily export of confirmed trades.')).toBeInTheDocument()
    expect(await screen.findByText('Dataset added')).toBeInTheDocument()
    expect(screen.getByLabelText('Name')).toHaveValue('')
  })

  it('keeps the dataset when the confirmation is cancelled, deletes it when confirmed', async () => {
    const user = userEvent.setup()
    renderWithProviders(<App />)

    await screen.findByText('Customer Transactions')
    await user.click(screen.getByRole('button', { name: 'Delete Customer Transactions' }))

    // Cancelling the confirmation keeps the row on the page.
    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(screen.getByText('Customer Transactions')).toBeInTheDocument()
    expect(screen.getByText('3 datasets')).toBeInTheDocument()
    expect(screen.queryByText('Delete "Customer Transactions"?')).not.toBeInTheDocument()

    // Confirming the deletion removes the row.
    await user.click(screen.getByRole('button', { name: 'Delete Customer Transactions' }))
    await user.click(screen.getByRole('button', { name: 'Delete' }))

    expect(await screen.findByText('2 datasets')).toBeInTheDocument()
    expect(screen.queryByText('Customer Transactions')).not.toBeInTheDocument()
    expect(await screen.findByText('Dataset "Customer Transactions" deleted')).toBeInTheDocument()
  })

  it('handles deleting a dataset that was already removed', async () => {
    const user = userEvent.setup()
    server.use(
      http.delete('/v1/datasets/:id', () =>
        HttpResponse.json({ code: 'not_found', message: 'Dataset not found' }, { status: 404 }),
      ),
    )
    renderWithProviders(<App />)

    await screen.findByText('Customer Transactions')
    await user.click(screen.getByRole('button', { name: 'Delete Customer Transactions' }))
    await user.click(screen.getByRole('button', { name: 'Delete' }))

    expect(await screen.findByText('That dataset was already removed.')).toBeInTheDocument()
    expect(screen.getByText('Customer Transactions')).toBeInTheDocument()
    expect(screen.getByText('3 datasets')).toBeInTheDocument()
  })

  it('filters the list by a tag and clears the filter again', async () => {
    const user = userEvent.setup()
    renderWithProviders(<App />)

    await screen.findByText('Customer Transactions')
    await user.click(screen.getAllByRole('button', { name: 'Filter by tag PII' })[0])

    expect(await screen.findByText('2 datasets')).toBeInTheDocument()
    expect(screen.getByText('Filtering by tag:')).toBeInTheDocument()
    expect(screen.queryByText('Product Inventory')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Clear tag filter' }))

    expect(await screen.findByText('3 datasets')).toBeInTheDocument()
    expect(screen.getByText('Product Inventory')).toBeInTheDocument()
    expect(screen.queryByText('Filtering by tag:')).not.toBeInTheDocument()
  })

  it('shows ten datasets per page', async () => {
    const user = userEvent.setup()
    addMockDatasets(12)
    renderWithProviders(<App />)

    expect(await screen.findAllByText(/^Mock dataset \d+$/)).toHaveLength(10)
    expect(screen.getByText('15 datasets')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '2' }))

    expect(await screen.findAllByText(/^Mock dataset \d+$/)).toHaveLength(2)
    expect(screen.getByText('Customer Transactions')).toBeInTheDocument()
    expect(screen.getByText('15 datasets')).toBeInTheDocument()
  })

  it('clears the tag filter when a dataset is created', async () => {
    const user = userEvent.setup()
    renderWithProviders(<App />)

    await screen.findByText('Customer Transactions')
    await user.click(screen.getAllByRole('button', { name: 'Filter by tag PII' })[0])
    expect(await screen.findByText('2 datasets')).toBeInTheDocument()
    expect(screen.queryByText('Product Inventory')).not.toBeInTheDocument()

    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Add dataset' }))

    expect(await screen.findByText('Trade Confirmations')).toBeInTheDocument()
    expect(screen.getByText('4 datasets')).toBeInTheDocument()
    expect(screen.getByText('Product Inventory')).toBeInTheDocument()
    expect(screen.queryByText('Filtering by tag:')).not.toBeInTheDocument()
  })

  it('moves back to the last page when the page disappears', async () => {
    const user = userEvent.setup()
    addMockDatasets(12)
    for (const id of ['12', '13', '14', '15']) {
      deleteMockDataset(id)
    }
    renderWithProviders(<App />)

    expect(await screen.findByText('11 datasets')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '2' }))
    await screen.findByText('Employee Directory')
    expect(screen.queryByText(/^Mock dataset \d+$/)).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Delete Employee Directory' }))
    await user.click(screen.getByRole('button', { name: 'Delete' }))

    expect(await screen.findByText('10 datasets')).toBeInTheDocument()
    expect(screen.getAllByText(/^Mock dataset \d+$/)).toHaveLength(8)
    expect(screen.getByText('Customer Transactions')).toBeInTheDocument()
    expect(screen.getByText('Product Inventory')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '2' })).not.toBeInTheDocument()
  })
})
