# Document Insights API

FastAPI service that accepts document text, queues it for async processing (simulated summarisation), and returns results. MongoDB for storage, Redis for rate limiting and caching.

## Running

```bash
docker compose up --build
```

API at <http://localhost:8000>, docs at <http://localhost:8000/docs>.

## Endpoints

- `POST /documents` — submit a document (returns `document_id`)
- `GET /documents/{id}` — poll status / get summary when done
- `GET /users/{user_id}/documents` — list documents, supports `?status=` filter and pagination
- `GET /health` — checks MongoDB + Redis

## Tests

```bash
pip install -r requirements.txt
pytest
```

## Design notes

**Worker**: asyncio.Queue drained by a pool of tasks running inside the FastAPI process. Simple and self-contained, but jobs would be lost if the process crashes. Would switch to ARQ or Celery + Redis in production.

**Race condition**: Worker uses `find_one_and_update` with `status: "queued"` in the filter — atomic op so two workers can't claim the same document.

**Rate limiting**: Redis counter per user (`rate:{user_id}`), incremented on submit, decremented on completion. Falls back to a Mongo count if Redis is down.

**Caching**: SHA-256 of content as key, stores summary in Redis with 24h TTL. Identical content won't be reprocessed.

`user_id` is just a string from the request — no auth. Would add JWT in a real system.

## What I'd do with more time

- Proper job queue (ARQ) so jobs survive restarts
- Auth — user_id shouldn't come from the client payload
- SSE/websocket push instead of polling
- Test coverage is pretty thin, would add more edge cases and maybe some integration tests with testcontainers
