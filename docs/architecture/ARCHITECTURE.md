# Architecture and boundaries

## Current desktop implementation

```text
Tauri / browser ── authenticated loopback ── PC FastAPI ── SQLite + external vault key
                                                 │              ↑
                                                 │         local worker
                       optional approved requests│
              ┌──────────────────────────────────┴───────────────┐
      one-use text preview                           encrypted assignment
         Gemini adapter                                  /schedule
                                                        VPS SQLite
                                                    worker + owner bot
```

The PC owns conversations, the memory graph and the authority to share a particular payload. It works without internet access. The optional server runs `jarvis.bridge:coordinator` with a separate database. It exposes only the scheduling protocol. Neither the server nor the bot receives a vault key. See [operator instructions](../operations/CORTEX.md).

- **Startup.** The checkout launcher verifies the loopback listener with an instance challenge and serializes startup. SQLite process locks exclude a second supervised worker. The native host receives a port and shortcut, with backend configuration removed. The user can stop the supervised server from Settings.
- **Graph.** SQLite triggers maintain one typed node per source row. The same transaction updates revisions and removes incident suggestions on text changes. Deletion cascades to edges. The API reads current decrypted text from original records and filters expiry. No separate search index duplicates private text. Session-protected events trigger view refreshes.
- **Atlas.** Schema 14 records source revisions and traversed edge timestamps in the transaction emitting the activity. Authenticated replay checks current rows, expiry and confirmation. The lazy renderer validates each batch again. Particle anatomy never supplies records or retrieval evidence. WebGL failure selects 2D.
- **Enrollment.** Schema 15 holds status, local budgets and a random credential reference. The separate vault entry uses authenticated encryption tied to its slot. No credential is present in the SQLite archive. Replacement revokes old previews and tests. The API supplies reviewed capabilities and observed usage to the client.
- **Execution.** Schema 16 adds versioned plans, steps and an audit log. The local worker uses two threads and transactional lease claims with expiry, version and token checks. It stores encrypted goals and proof digests. Results are reconstituted from still-current sources. Pause, cancellation and Stop Jobs invalidate leases. Each new plan needs fresh approval. A separate, explicit cloud question can reference only selected evidence from the current validated version.
- **Retrieval.** Local phrase matching and optional concept-term cosine ranking produce up to five primary records. A single traversal can extend the set to eight through confirmed relationships. Project queries include global records. Conflicts, duplicates, supersession, inferred and provider-context edges do not expand answers. The response carries cited IDs and traversed links for the renderer. Consolidation uses bounded recent candidates by project and term. It proposes links without merging records.
- **Cloud.** A fresh approved probe must match the configured key and model. The server regenerates the exact preview using current records before dispatch. The nonce binds to the authenticated session, revisions and payload, expires in 90 seconds and is consumed before the provider call. Provider text never enters the skill dispatcher. Supplied context is linked separately from model claims.
- **Scheduling.** The PC holds local scheduling before an owner-confirmed encrypted assignment. The server uses the origin ID for idempotency. Responses bind to a request nonce. A lost receipt leaves the PC on hold, including after restart. The server owns execution while the PC is offline. Status refresh is user-controlled. One-time Telegram acknowledgements update the occurrence, leaving recurrence untouched.
- **Scope.** The SVG map projects a bounded subset. List and filters expose larger working sets. Local graph reads and lexical ranking still scale with the number of PC records. The lightweight server requires no graph engine, embedding service or model runtime.

## Earlier target topology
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

## Project missions

Schema 17 adds `agent_grants` and `agent_results` to the existing PC database. Encrypted scope and versioned tool results use the local vault. The approval nonce, timestamps, status and digest metadata stay local. Restore revokes grants and cancels unfinished agent work. Historical artifacts, including any selected excerpts, survive as encrypted snapshots. The explicitly approved Markdown export is a separate plaintext copy.

- Authenticated `GET /api/v1/agent/folders` lists PC-configured choices. `POST /api/v1/agent` creates a review with pinned folder identities and optional revision maps. The existing mission detail and decision endpoints handle the one-use approval, history and controls. Revisions are checked again before dispatch and checkpoint commit.
- `agent_planner` selects required checks for the supported objective. The local planner or the Gemini adapter returns a version 1 blueprint with ordered dependencies and effort. The [structured output schema](https://ai.google.dev/gemini-api/docs/structured-output) permits only read tool names. Server validation rejects unknown fields, missing mandatory reads, cycles, duplicates and extra authority. The grant pins a wizard slot, verification and model. Quota reservation and a durable dispatch marker prevent silent replays. Cancellation invalidates leases and discards late responses.
- `agent` expands criteria and typed reads into durable steps. Two worker slots are shared across all missions. A 30-second lease, at most three attempts with backoff for transient failures, and one serialized local replan bound recovery. Stale selected revisions, a repeated project change or a failed validation block delivery. Add new tools explicitly to the typed registry, argument policy, planner permissions and verifier. The model cannot supply executable arguments.
- `agent_tools` applies input and output contracts and cooperative four-second limits. Filesystem traversal pins directory identities, refuses unsafe links and bounds bytes and depth. Slow OS calls are not forcibly interrupted. Tool events contain a name and mission identifier. Only actual record and confirmed edge references enter the revision-checked Cortex activity feed.
- `agent_verifier` reruns the selected checks, compares evidence fingerprints, recomputes the report and checks the objective and citations. It repeats verification before delivery. A live database lease protects exclusive create and read-back. The receipt is a snapshot at delivery. A concurrently edited filesystem is not a transactional snapshot. Use a stable local project. See [operator limits](../operations/PROJECT_AGENT.md).

## Live intelligence

The PC exposes an authenticated capability list, per-run source review and a same-origin voice channel. Schema 18 stores only the diagnostic status, time and HTTP latency alongside the wizard configuration. A successful test binds the active model and credential for up to 24 hours. The credential stays in the existing vault.

Voice requires a loopback client. An authenticated POST issues a ten-second single-use ticket bound to the current session. The first WebSocket frame consumes that ticket. The server monitors lock, logout, stop and integration validity. The local decoder handles short English commands. Optional Gemini Live uses a separate connection with manual activity boundaries and bounded audio. No transcripts or PCM enter SQLite, provider prompts for missions, or Cortex history. Cortex receives capture levels and playback events through the audio UI.

Source choices are server-owned. The validated plan may select the approved reference reader once. Calendar and Gmail imports project only event summaries and dates or message subjects. A public read needs the exact destination and a durable dispatch marker. The verifier checks the stored snapshot without repeating the GET. Local sources are read again to detect changes. The report is plaintext and its verification receipt applies at delivery. See [operating instructions](../operations/LIVE_INTELLIGENCE.md).
