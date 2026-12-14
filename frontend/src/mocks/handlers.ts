// The MSW handlers for the dataset API: a small stand-in for the backend.
// Tests that need error responses override handlers with server.use(...).

import { http, HttpResponse } from 'msw'
import { addMockDataset, deleteMockDataset, listMockDatasets } from './db'

export const handlers = [
  http.get('/v1/datasets', ({ request }) => {
    const url = new URL(request.url)
    const limit = Number(url.searchParams.get('limit')) || 50
    const offset = Number(url.searchParams.get('offset')) || 0
    const { records, total } = listMockDatasets({
      tag: url.searchParams.get('tag'),
      limit,
      offset,
    })
    return HttpResponse.json({
      data: records,
      meta: { pagination: { total, limit, offset } },
    })
  }),

  http.post('/v1/datasets', async ({ request }) => {
    const body = (await request.json()) as { name: string; owner: string; description: string }
    const dataset = addMockDataset({
      name: body.name.trim(),
      owner: body.owner.trim(),
      description: body.description.trim(),
    })
    return HttpResponse.json({ data: dataset }, { status: 201 })
  }),

  http.delete('/v1/datasets/:id', ({ params }) => {
    const deleted = deleteMockDataset(String(params.id))
    if (deleted === null) {
      return HttpResponse.json({ code: 'not_found', message: 'Dataset not found' }, { status: 404 })
    }
    return HttpResponse.json({ data: deleted })
  }),
]
