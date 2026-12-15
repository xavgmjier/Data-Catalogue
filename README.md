# Data Catalogue

A small data catalogue app. Datasets are added through a form, and each one is automatically given tags and a short summary.

## Description

### Approach

Attempting this task, my goal was to build a FastAPI backend and a React frontend that work together to register datasets, curate them with tags and a summary when they are created, and list and delete them.

I adopted an iterative, modular approach, with tests written alongside each piece and a focus on simplicity. I built the backend first, so the shape of the API was determined before the frontend depended on it. Each piece went in as its own small commit, before moving on to the frontend.

Since the brief allows either real LLM integration or a keyword mock for the curation, I went with a keyword mock. It means the project runs without having to supply an API key or an account, and the same input always gives the same tags and summary, which keeps it easy to test. Curation is a single function, so a real LLM call could replace it without touching the rest of the application.

---

### Tech Choices

I chose **Python** with **FastAPI** for the backend (as preferred in the brief), which allowed for good request validation and async support. **Pydantic** defines the request and response models, and **pydantic-settings** reads configuration from environment variables or a `.env` file. For running the app I used **Uvicorn** as the ASGI web server. Data is held in memory, as the brief allows, behind a small store class. For logging I went with a structured JSON format, with a request ID on every line so a single request can be followed through.

During development, I opted to use **pytest** and **httpx** for testing, with **Ruff** for linting and formatting.

For the frontend, I chose **React** with **TypeScript**, built with **Vite**. **Mantine** provides the components, and **TanStack Query** handles fetching and caching the data that populates the list. It also refreshes the list every 30 seconds, so changes made elsewhere show up without a reload. Requests use the native browser `fetch`. I added **Zod** for schema validation to check every response from the API, and the form input, rather than trusting the shape of the data. In development, Vite forwards `/v1` requests to the backend, so there is no CORS setup.

Frontend tests use **Vitest**, **Testing Library** and **MSW**, which fakes the API while tests run, and **Prettier** handles formatting.

Both services can also be started together with **Docker Compose**.

## Getting Started

You will need either Docker, or Python (3.12) and Node.js (22+) installed on your machine.
If using Docker, please ensure that it is up and running on your machine first.
The following commands must be entered in your terminal.

### Option 1: Docker

1. Clone the repo
   ```bash
   git clone https://github.com/xavgmjier/Data-Catalogue.git
   cd Data-Catalogue   # change the working directory to that of the project
   ```
2. Build and start both services
   ```bash
   docker compose up --build
   ```
3. Interact with the services
    ```bash
    frontend - http://localhost:8080 # Navigate to this address in the browser
    backend - http://localhost:8000 # The API can be interacted with directly via http
    ```

4. Tear down the environment
   ```bash
   docker compose down   # stop and remove everything
   ```

### Option 2: Run locally

The repo must have been cloned as in step 1 of option 1.
Use two terminals, one for each service.

1. Backend
   ```bash
   cd backend
   python -m venv .venv
   source .venv/bin/activate    # on Windows ONLY: .venv\Scripts\activate
   pip install -r requirements.txt # install the necessary python packages to run the project
   uvicorn app.main:create_app --factory # uvicorn should default to and serve on port:8000
   ```
2. Frontend
   ```bash
   cd frontend
   npm install   # install the necessary npm packages to run the project
   npm run dev
   ```
3. Open the app at `http://localhost:5173`.

4. Call the API at `http://localhost:8000`.

_Note: Everything has a default, so there shouldn't be anything to set up initially. To change something (page sizes, log level, curation timeout), copy `.env.example` to a new `.env` file in the `backend` folder, then modify the values. Data is held in memory, so restarting the backend brings back the three seed datasets. Use `npm run dev` for the frontend rather than `npm run preview`, as only the dev server forwards the API requests._

---

### Using the App

Datasets are listed underneath the form, sorted by newest first.

- Name, owner and description are all required fields. Empty fields show an error under the input and nothing is sent.
- Each row has a delete button, which asks for confirmation first.
- Clicking a tag filters the list by that tag. Clicking the tag above the list removes the filter.
- The list shows 10 datasets per page.

### Running the API

You can test the endpoints using `curl` or your favourite HTTP client.

```bash
curl localhost:8000/v1/datasets
curl "localhost:8000/v1/datasets?tag=finance&limit=10"
curl -X POST localhost:8000/v1/datasets \
  -H "Content-Type: application/json" \
  -d '{"name": "Trade Confirmations", "owner": "Middle Office", "description": "Daily export of confirmed trades including instrument type, counterparty, notional value, and settlement date."}'
curl -X DELETE localhost:8000/v1/datasets/1
```

That POST responds with a 201 and the new dataset, with its tags and summary filled in:

```json
{
  "data": {
    "id": "4",
    "name": "Trade Confirmations",
    "owner": "Middle Office",
    "description": "Daily export of confirmed trades including instrument type, counterparty, notional value, and settlement date.",
    "tags": ["trading", "finance", "settlements", "daily"],
    "summary": "A daily export of confirmed trades covering instrument type, counterparty, notional value and settlement date.",
    "created_at": "2026-12-14T09:30:00Z"
  }
}
```

### API Reference

All endpoints live under the `/v1` prefix. Generated `/docs` pages are switched off, so this section is the reference.

**Endpoints**

| Endpoint                  | What it does                                                          |
| ------------------------- | --------------------------------------------------------------------- |
| `GET /v1/datasets`        | List datasets, newest first, with an optional tag filter and paging   |
| `POST /v1/datasets`       | Create a dataset, curated with tags and a summary (responds with 201) |
| `DELETE /v1/datasets/:id` | Delete a dataset (responds with the `id` and `name` that was removed) |

**List Query Parameters**

| Param    | Notes                                              |
| -------- | -------------------------------------------------- |
| `tag`    | Exact match on one tag, ignoring case              |
| `limit`  | Number of datasets to return (default 50, max 100) |
| `offset` | Number of datasets to skip (default 0)             |

**Responses**

Successful responses are wrapped in `{ "data": ... }`. The list also has `meta.pagination`, which holds `total`, `limit` and `offset`. Errors always look like `{ "code", "message", "errors?" }`, where `errors` maps a field name to its message.

| Code                 | Status | When                                                         |
| -------------------- | ------ | ------------------------------------------------------------ |
| `validation_error`   | 400    | A field is missing or invalid, or a query parameter is wrong |
| `not_found`          | 404    | The dataset (or the path) does not exist                     |
| `method_not_allowed` | 405    | The path exists but not for that method                      |
| `curation_failed`    | 500    | The curation step failed                                     |
| `internal_error`     | 500    | Anything unexpected                                          |

**Creating a dataset**

`name`, `owner` and `description` are all required and are trimmed before they are checked. `name` and `owner` can be up to 100 characters and `description` up to 1000. Duplicate names are allowed. Seed datasets have the ids `1`, `2` and `3`, and new ones carry on from `4`. An id is never reused after a delete.

---

### Architecture and Modularity

Arranging each service into layers helped with structure and aided the modular approach. In the backend each layer talks to the one below it:

```text
backend/
  app/
    api/v1/       routes for the dataset endpoints
    services/     dataset logic and the curation
    store/        the in-memory store
    models/       request and response models
    core/         error handling and logging
    config.py     settings
    main.py       builds the app
  tests/
```
On the backend, a request passes through three layers: the route checks the input and shapes the response, the service holds the logic, and the store holds the data.

- Routes only deal with HTTP. They read the request, call the service and wrap the result in the envelope. Anything that is a decision about datasets lives in the service.
- The store is a small class with a lock around every operation, so two requests can't interfere with each other. It hands out copies rather than the stored records, so nothing outside can change them by accident. Ids are sequential and are never reused after a delete.
- Curation is a single async function that is handed to the app when it is built, wrapped in a timeout. A failure or a timeout becomes one `curation_failed` error, the original cause is logged and nothing is stored.
- Curation runs before the store is touched, so a slow curation never blocks other requests. There is a test that lists datasets while a create is stuck in curation.
- Pydantic models check every request: required fields, trimmed values and length limits.
- Every log line is JSON and carries a request ID. It is echoed back in the `X-Request-ID` response header.
- Tests build a fresh app for every test, so no test can affect another. Fake curators make it easy to test the failing and slow cases without the real keyword rules getting in the way, and there are tests for simultaneous creates and simultaneous deletes.

```  
frontend/
  src/
    api/          fetch client, Zod schemas and the dataset requests
    components/   the form, the list, a row and the tag filter
    hooks/        the TanStack Query hooks (list, create, delete)
    utils/        validation, query keys, notifications and paging
    mocks/        the fake API used by the tests
```

On the frontend, data flows one way, components call hooks, hooks call the API functions, and the API functions go through a single request function.

- Components never make direct HTTP requests or calls. Each operation has its own TanStack Query hook.
- Zod schemas act as the source of truth. The TypeScript types for datasets, responses and the form input are all derived from them, so the types and the runtime checks can't drift apart.
- Delete operations wait for the server before the row disappears, rather than updating the screen first, so what's displayed always matches what the backend holds.
- Messages shown to the user are all in one file, so the wording stays consistent and is easier to manage.
- Tests run against a fake API at the network level using MSW, so they exercise the real hooks, request function and Zod schemas. The fake database is reset after every test.

### How the Curation Works

Curation is a keyword mock, so it needs no network and gives the same result every time.

- **Tags:** around 25 keyword rules cover finance and general business topics (trading, settlements, inventory, HR and so on). Up to 3 topic tags are used. A `PII` tag is added if the text mentions personal data such as customers, emails or salaries, and a frequency tag (`hourly`, `daily`, `weekly`, `monthly` or `quarterly`) is added if one is mentioned. That makes 5 tags at most. If fewer than 2 topic tags match, words from the name are added to make up the difference.
- **Summary:** one sentence is rebuilt from the description, such as "A daily export of confirmed trades covering instrument type, counterparty...". If the description doesn't fit that pattern, the first sentence is used instead. Summaries are cut at 160 characters.

### Edge Cases & Considerations

During the development phases, several edge cases were identified and handled. These include but are not limited to:

- **Validation in two places:** Input is checked in the form before anything is sent, and again by the backend. If the server rejects a field, the message shows under the matching input.
- **Stale lists:** Lists refresh every 30 seconds. If a refresh fails, the list already on screen is kept.
- **Deleting something already gone:** If a dataset was removed elsewhere, the app says so and refreshes the list.
- **Disappearing pages:** If the last dataset on the last page is deleted, the list moves back to the last page that still exists.
- **Unexpected responses:** If the API ever answers with a shape the frontend doesn't expect, Zod rejects it and the app shows an error instead of breaking.

The keyword curation has some known limits:

- Tags come from keywords, so a common word can add a tag the dataset doesn't deserve. A dataset called "Security Logs" described as "Daily log of security events across the network." gets tagged `securities` (as well as `telemetry` and `daily`), because "security" is one of the securities keywords.
- Abbreviations such as "etc." are not treated as the end of a sentence, so a description that uses one can end up with a longer summary.
- Summaries are split on words like "with" and "including", so a description that uses them in an ordinary way can give an awkward sentence.

### Running the Tests

```bash
cd backend
pip install -r requirements-dev.txt   # adds the test and lint tools
pytest -q                             # run the full test suite
ruff check .                          # lint
ruff format --check .                 # check formatting
```

```bash
cd frontend
npm test                  # run the full test suite
npm run typecheck         # verify TypeScript types
npm run format:check      # check formatting
```

Backend tests call the API through a test client, and frontend tests render the whole app against a fake API using MSW.