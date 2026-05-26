# Blackbox Ledger Architecture Notes

## System Shape

```text
Next.js chat UI
  -> FastAPI SSE chat API
  -> TracedLLM SDK
       -> OpenRouter Free Models Router (demo default)
       -> OpenAI (optional configured provider)
  -> authenticated ingestion API
  -> Redis Stream + consumer group
  -> worker
  -> PostgreSQL
  -> logs and metrics APIs
  -> dashboard
```

The chat route owns conversation workflow; the SDK owns model instrumentation; ingestion owns
validation, redaction, buffering, and persistence delivery semantics. This makes telemetry reusable
for another LLM caller without coupling it to chat history.

## Ingestion Flow

1. The UI sends a message with a server-approved provider choice.
2. FastAPI creates or resumes a conversation, stores the user message, and loads its ten most
   recent messages as short context.
3. `TracedLLM` creates a request ID, starts a UTC timer, and streams through the selected adapter.
4. The route forwards output chunks over SSE; successful completion stores the assistant message.
5. The wrapper creates telemetry on success, error, timeout, or cancellation and submits it with
   an internal ingestion key.
6. Ingestion validates statuses, numeric values, timestamp order, and conversation references,
   then redacts preview/error text and appends the event to a Redis Stream.
7. A consumer-group worker writes the inference row and acknowledges the event after commit.
8. Interrupted/uncommitted events are reclaimed; records failing three deliveries are copied to a
   dead-letter stream and acknowledged out of the main stream.

## Providers And Streaming

Both providers conform to the same streaming chunk contract, including eventual token usage.
OpenRouter uses `openrouter/free` for the zero-cost demo and records a returned routed model in
metadata where available. OpenAI preserves the original provider integration and is exposed only
when its key is configured.

SSE fits this interaction because tokens travel primarily from server to browser. The stream emits
conversation metadata, token chunks, completion, cancellation, and structured errors. A cancelled
conversation stops accepting new messages and does not retain a partial assistant reply.

## Storage And Privacy

`conversations` stores lifecycle state; `messages` stores resumable product history;
`inference_logs` stores operational telemetry. Unique request identifiers make retries idempotent,
and indexes support dashboard filters and aggregates. Status and non-negative telemetry constraints
are enforced at both validation and database layers.

Telemetry previews are regex-redacted before persistence. Transcript messages remain unredacted to
support resumption, which is an explicit demo tradeoff requiring retention controls and stronger
policy before production use.

## Scaling And Operations

- Backend and ingestion workers can scale independently; Redis consumer groups distribute writes.
- `/ready` requires PostgreSQL and Redis connectivity so orchestration removes unhealthy APIs.
- Kubernetes manifests provide persistent single-node k3s demo hosting, GHCR image deployment,
  migrations, TLS ingress, basic authentication, and public-request throttling.
- At larger volume, use a managed durable broker, batch inserts, time partitioning, metrics
  rollups, dead-letter alerting, OpenTelemetry correlation, and multi-tenant authorization.
