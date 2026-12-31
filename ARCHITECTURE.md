# Architecture and boundaries

## Logical topology
```
Web UI / Telegram Bot / Call worker / Local PC client
                         |
                  authenticated ingress
                         |
                  FastAPI core (VPS)
       Identity + Conversation + Mission + Policy + Audit
                         |
       +-----------------+------------------+
       |                 |                  |
Model router       SQLite + backups     Skill registry
       |                 |                  |
Gemini/Mock/        Scheduler &         approved tools /
optional Ollama     job worker          device queue
                         |
            outbound paired PC connection
```
The owner-facing web UI is not the source of truth. The VPS holds durable state, scheduler, and policy. A separate media worker handles native calls and may be restarted independently. The PC worker connects outbound and exposes only a scoped skill set; no public unauthenticated remote-control port. When it is offline the rest of the system still operates. Heavy AI models are not deployed to the 2 GiB host.

## Components
- **API:** single-owner session authentication, conversations, task/mission CRUD, event stream, device and connector management, approvals, audit, health.
- **Orchestrator:** converts intent into typed steps; sends steps through policy; tracks execution and human intervention. External responses are data.
- **Model router:** configurable provider adapters; model capabilities/availability/quota flags; timeouts and structured-output validation. Model cannot call APIs directly.
- **Scheduler:** persistent due-job scan, lease/lock, retry/backoff, idempotency; separate worker with bounded concurrency.
- **Skills:** manifests describe version, schemas, risk, timeouts, permissions and side effects. Execution wrapper validates all calls and logs minimal facts.
- **Media worker:** Telegram user session only for calls, frame conversion, connecting to Gemini Live, voice activity/interruptions, call state machine. Falls back to clearly labeled unavailable status.
- **Desktop connector:** authenticated pairing, outbound channel, heartbeat and capability inventory; action runner with fixed allowlisted handlers and restricted directories.
- **Connectors:** Bot API first; scoped GitHub, Gmail, calendar, system/VPS read-only integrations later. Never ask a model to manage raw credentials.
- **Observability:** structured sanitized logs, health and readiness, local metrics; log rotation; no exported recordings by default.

## Runtime choices
React + TypeScript + Vite frontend candidate (single static build); FastAPI Python backend; SQLite WAL + migrations; scheduler using DB leases; Docker Compose for deployment; mock model provider for deterministic development. Keep one worker initially. Redis/PostgreSQL/websocket broker can be introduced only if measured need warrants.

## Suggested repository structure (future)
```
apps/web/                # React dashboard
apps/api/jarvis/         # API, domain, model routing, policy
apps/worker/             # scheduler and bounded background execution
apps/telegram_bot/       # chat channel
apps/calls/              # isolated native-call adapter
apps/desktop_agent/      # Linux/Windows clients
packages/contracts/      # versioned JSON Schemas / shared types
tests/                   # unit, integration, e2e, fixtures
infra/                   # Docker, reverse proxy, backups
docs/                    # expand specs when implementation begins
```
Only Markdown is committed in planning phase; structure is proposed.

## Execution flow
1. Authenticate actor; assign correlation ID, timestamp and conversation.
2. Load scoped context; redact secrets; make a bounded model request.
3. Validate structured intent and tool arguments. Decide risk, authorized target and approval.
4. Persist action/mission before execution; require approval if indicated; keep cancellation possible.
5. Execute with timeout, explicit credentials scoped to the tool and idempotency key.
6. Verify actual result; mark success/failure/unknown accurately. Persist audit and notify according to preferences.
7. Model may summarize verified results, never override them.

## Resilience
Use durable IDs and distinguish requested vs confirmed effects. Retries are safe only for idempotent steps; uncertain external effects require recheck. On outage use deterministic local reminders and queued retries, not invented outputs. Event streams reconnect using last event ID. Recover interrupted jobs from leases. Treat provider and device downtime as ordinary state.
