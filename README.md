# Blackbox Ledger

Lightweight LLM inference logging, ingestion, and observability for AI applications.

Blackbox Ledger is a multi-turn chatbot whose model calls produce near-real-time telemetry. The
application includes a traced LLM wrapper, authenticated ingestion API, durable Redis Stream
worker, PostgreSQL storage, live logs, and operational dashboards.

## Features

- Streaming multi-turn chat with a rolling 10-message context window
- Provider selection: OpenRouter Free Models Router by default, optional OpenAI
- Conversation list, resume, and cancellation
- Inference tracing for model, provider, status, latency, tokens, timestamps, previews, and errors
- PII redaction before telemetry persistence
- Redis Stream ingestion with acknowledgements, retry recovery, and a dead-letter stream
- Dashboard for latency, throughput, tokens, errors, and provider/model breakdown
- Docker Compose local environment and k3s deployment manifests

## Architecture

```text
Browser -> Next.js UI -> FastAPI chat/SSE -> TracedLLM -> OpenRouter Free or OpenAI
                                      |
                                      v
                            Authenticated ingestion API
                                      |
                                      v
                           Redis Stream consumer group
                                      |
                                      v
                          Worker -> PostgreSQL -> dashboards
```

`TracedLLM` is the instrumentation boundary: route handlers do not call model clients directly.
It records one event per inference request and posts that event to ingestion independently of the
chat response path.

## Quick Start

1. Copy the environment template:

```bash
cp .env.example .env
```

2. For a real no-cost-provider demo, create an OpenRouter key and set:

```bash
OPENROUTER_API_KEY=your-openrouter-key
DEFAULT_PROVIDER=openrouter
ALLOW_MOCK_LLM=false
INGESTION_API_KEY=replace-this-local-secret
```

OpenRouter's `openrouter/free` route selects an available free model and is subject to its free
plan limits. To exercise the already-supported paid provider, optionally set `OPENAI_API_KEY`.
When `ALLOW_MOCK_LLM=true`, local development works without an OpenRouter key by streaming a
deterministic mock response; hosted environments must set it to `false`.

3. Start the full stack:

```bash
docker compose up --build
```

4. Visit:

- UI: `http://localhost:3000/chat`
- Health: `http://localhost:8000/health`
- Dependency readiness: `http://localhost:8000/ready`
- API docs: `http://localhost:8000/docs`

## APIs And Flow

`GET /api/v1/providers` returns configured model choices without exposing credentials. The hosted
default is OpenRouter Free; OpenAI is selectable only when its key is configured.

`POST /api/v1/chat/stream` creates or resumes a conversation and returns Server-Sent Events:
`conversation`, `token`, `done`, `cancelled`, or `error`. The user message is saved immediately;
the assistant response is saved only after successful completion. A cancelled inference is logged
but does not persist a partial assistant response into resumable history.

The wrapper posts telemetry to `POST /api/v1/ingest/inference-log` using `X-Ingestion-Key`. The
API validates payload semantics and conversation references, redacts preview fields, then appends
an event to Redis Streams. Workers acknowledge records only after PostgreSQL commits; failed
pending records are reclaimed and dead-lettered after three failed deliveries.

## Database Design

`conversations` holds chat sessions and their active/cancelled status.

`messages` holds user-visible transcript data needed to resume a conversation. Assistant messages
are correlated to inference rows using `request_id`.

`inference_logs` holds observability data: provider, model, status, latency, token usage,
timestamps, preview fields, error details, and flexible `log_metadata`. For OpenRouter calls,
`log_metadata.routed_model` records the selected underlying model when returned by the provider.

Schema decisions:

- Product transcript data and operational telemetry are separated because they have different
  retention and query patterns.
- Unique `request_id` values make Redis retries and replay idempotent.
- Indexed provider/model, status, timestamp, and conversation fields support dashboards and
  diagnostics.
- Database check constraints backstop API validation for statuses and numeric telemetry.

## Privacy And Failure Handling

Telemetry input/output previews and provider error text are redacted for common emails, phone
numbers, card-like values, bearer/API-key headers, and OpenAI-style keys before storage. Full chat
messages remain stored to enable resume behavior; a production deployment should add retention
and tenant-specific privacy policy.

- A provider exception is logged as `error`; timeout-like failures are logged as `timeout`.
- An observed stream cancellation is logged as `cancelled`.
- Telemetry submission is retried once and never turns a successful model response into a failed
  user request.
- Redis pending entries survive worker interruption and are reclaimed; permanently failing rows
  go to the configured dead-letter stream.

## Verification

```bash
cd backend && ./.venv/bin/python -m pytest -q
cd ../frontend && npm run lint && npm run build
```

GitHub Actions repeats tests, lint/build, and backend/frontend container builds. Tagged releases
publish images to GitHub Container Registry.

## Deployment

The `k8s/` directory provides a single-node k3s demo topology with PostgreSQL and Redis
persistence, an Alembic migration Job, API and worker Deployments, frontend Deployment, and a
TLS ingress protected by basic authentication and request rate limiting. See
[`k8s/README.md`](k8s/README.md) for replacement values and deployment steps.

## Demo Evidence

After deploying to the assignment domain, add these submission artifacts before sharing the
repository:

- Hosted application URL and reviewer access instructions
- Screenshot of an OpenRouter Free streamed conversation
- Screenshot of the latency/throughput/error dashboard after multiple requests
- Screenshot of a redacted trace detail view
- Screenshot of cancel and resume behavior

This repository includes the application and deployment path; the final hosted URL and screenshots
must correspond to the deployed VPS/domain instance rather than fabricated placeholders.

## Tradeoffs And Improvements

- OpenRouter Free makes evaluation possible without paid inference, but free-model selection and
  quotas reduce repeatability; OpenAI remains available for a pinned paid model.
- SSE is simpler than WebSockets for one-way token streaming.
- Metrics query raw inference rows; higher volume should introduce rollups or materialized views.
- Redis Streams provide pragmatic delivery safety, but a production system should add dead-letter
  inspection tooling and alerting.
- Further improvements include authentication/tenant isolation, configurable retention, cost
  estimation, OpenTelemetry traces, and managed highly available infrastructure.
