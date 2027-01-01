# JARVIS — Implementation playbook

This is the execution document for the coding agent. It complements docs/planning/BACKLOG.md rather than replacing its IDs. Owner has requested documentation; the coding agent that receives the repository may start implementation when asked. No services have been deployed.

## 0. Preflight and Git workflow
- Inspect working directory, `git status`, current branch/remote, latest commits and all Markdown. Preserve owner changes. Confirm dependency toolchains installed (Python, Node, Git, Docker optional for local); choose versions from supported official docs, pin them and record in docs/architecture/DECISIONS.md. Do not assume the environment has Docker/GPU or credentials.
- Work on feature branches `feat/jarvis-m1-core`, `feat/jarvis-m2-gemini-telegram`, etc. Small coherent commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`). No empty commits or rewriting history. Do not push/merge without the owner's instructions. PRs summarize actual change, risk, tests and limitations. Keep main stable.
- Track every selected J-ID in docs/planning/PROGRESS.md with completed criterion, test command, observed result, commit reference and next steps; update docs/planning/BACKLOG.md status as tested. Never invent green tests or alter tests just to pass.
- Implement one usable slice at a time. When integration credentials unavailable, finish mock behavior, add clear connection flow and report blocker instead of stopping all coding.
- Ask only when an unresolved choice materially changes scope or requires credentials, paid spending, external exposure, or an irreversible action.

## Sprint 1 — Local runnable core (J-001 – J-009)

### 1A. Scaffold and contracts (J-001/J-003)
Create the proposed mono-repo layout from docs/architecture/ARCHITECTURE.md. Add Python dependency manifest/lock, TypeScript package lock, local Docker Compose profile if supported, lint/test configuration, .gitignore, .env.example with placeholders, documentation for local run/test. Do not commit credentials/db/logs. Prefer simple scripts (`make dev`, `make test`, `make lint` or equivalent) working from fresh clone. Keep mock provider default.
Implement SQLite migrations and schema versions, typed entities, UTC timestamps, unique occurrence/dedup keys. Unit tests fresh database, migrations, constraints. Use isolated temp DB for tests, never owner data.

### 1B. Core auth, tasks and scheduler (J-002/J-004/J-005)
Single-owner bootstrap with explicit secret/password hash/session; no default password or open protected API. Implement /health/live and /health/ready without sensitive data. Task CRUD via typed API, local timezone conversion, recurrence, cancellation. Persistent jobs lease/claim in transaction, worker restart recovery, idempotency, timeout/expiry/backoff. Test duplicate claim, worker crash after claim, cancellation and retry; sending is fake/test sink until Telegram integration.

### 1C. Brain, policy, memory (J-006/J-007/J-008)
Model adapter interface, deterministic mock; select known typed skills, strict input validation, result verification. Persist messages, action proposals, approvals and audit. Deny unknown tools; require exact approval for risky/external effects, no model shell. Memory CRUD with source, edit/delete/export, retrieval limits, secret rejection. Test prompt injection, denial/expiry/replay, misleading model results, malformed tool call. Model mock must not masquerade as Gemini.

### 1D. Dashboard and UI (J-009)
Build cohesive app shell and routes with docs/design/DESIGN_SYSTEM.md and docs/design/UX_UI.md. React consumes actual API for chat, tasks, missions, memory, device placeholder state, settings/approval and events. Loading/empty/error/offline states should work. Show explicit mock mode and connected state. No fabricated telemetry or placeholder counts presented as live. Keyboard/mobile/reduced motion. Include one honest smoke demo: create reminder, see it, restart worker, see a single verified mock delivery, cancel another, record action history.

**Sprint 1 exit:** clean setup documented, lint/typecheck, API unit/integration, browser E2E run; verify core works without network/API credentials. Report missing toolchain, no fake proof. Owner can run app locally.

## Sprint 2 — Gemini and Telegram messaging (J-010 – J-014)
1. Use docs/ai/API_ACCESS.md. Confirm actual free-tier dashboard, securely inject existing key in ignored environment; make one harmless text request, validate response and record HTTP outcome without credentials. Discover model IDs; use Flash-Lite as default, Flash only complex tasks. Free dashboard caps as baseline, configurable. Test quota exhaustion without paid fallback. No paid billing or paid-only tools.
2. Integrate Gemini using official SDK or documented REST, provider adapter separate from domain. Use structured tool declarations and validation; timeouts/backoff, request/session budget, status. Provide mock and missing-key path.
3. Telegram bot: dedicated token entered securely by owner, explicit owner ID allowlist, long poll, dedup, verify callback ownership. Text command, reminders/notifications, approval buttons, voice notes with configurable STT/TTS. Never send to third parties; complete read-only and synthetic fixture tests first.
4. Test real owner-only notification with permission, verify sent status and failure handling. Mark STT/TTS unavailable if not proven. Record actual quota, model and test date. 

**Sprint 2 exit:** real chat model test, one authorized Telegram delivery, demonstrated quota guard, no leaked secret. If connector/key not supplied, mark precise blocker; mock path remains complete.

## Sprint 3 — Native Telegram calling (J-015/J-016)
Technical spike separate branch; no assumption normal bot accepts calls. Use dedicated legitimate Telegram user account and owner-controlled auth; no second number purchase on agent's initiative. Pin PyTgCalls + NTgCalls versions after compatibility check. Implement signaling adapter state machine, owner-only peer allowlist, one call, quiet-hour/cooldown policy, media frame bridge and explicit hangup. First prove both directions with synthetic or spoken test audio; then integrate eligible Gemini Live 1 speech-to-speech. Test interruption, latency, two-way audio, hangup, timeout, provider error and quota, target client versions. Use a mock call adapter for CI.
**Gate:** connected status alone is insufficient: actual two-way media in both directions and teardown must be tested with owner. If blocked, retain bot voice notes plus optional web live voice invitation. Do not claim native calls complete.

## Sprint 4 — Devices, skills, connectors (J-017 – J-020)
Implement secure pairing, revocation, outbound authenticated channel, read-only heartbeat and metrics. First Linux client, Windows compatibility later; use restricted directories and local allowlist; no arbitrary shell or root. Test false device ID, expired and replayed token, disconnect/offline UI. Add approved small actions (open known app, list scoped files) and clearly show outcome. Build one read-only GitHub skill, later scoped Gmail/calendar. Exact approval previews for external writes; no sends in tests. Preserve user account scope and secrets. Verify permissions cannot be granted by model/tool output.
**Gate:** read-only health works; offline PC leaves core functioning; action denied safely outside allowlist; reconnect/revoke tests pass; agent UI visible.

## Sprint 5 — Missions, proactive workflow, deployment (J-021 – J-023)
Implement goal-to-plan, step dependencies, persisted status and evidence, partial failures, cancel/pause/resume, scoped specialist roles if necessary. Run real example built from safe mock/read-only inputs. Morning brief and event alerts, quiet hours/dedup. Deployment on existing 2 GiB VPS only after owner approves; no new paid resources. Docker Compose build, private network/TLS, secret injection, DB backup/restore, health checks/resource caps, monitoring. Measure target RAM/CPU/disk under one active job/call. Document rollbacks and credit migration; run security checklist before release.
**Gate:** restart resilience, authenticated deployment, no critical findings, cost controls verified, restore proven with synthetic data, owner acceptance. Don't deploy public unauthenticated access.

## Sprint 6 — Optional enhancements (J-024 – J-026)
Local Ollama/quantized model and local speech processing on PC, benchmark VRAM/latency; model routing privacy. Wake word opt-in; indicator and kill switch. Skill SDK and specialists with typed contracts, resource limits, audit. Mobile PWA and advanced personalization only after core useful. Avoid gratuitous dependencies.

## Per-sprint handoff
At end of each sprint provide:
- IDs and status (implemented / verified / blocked), actual files and Git commits;
- exact start/build/test commands from clean checkout;
- observed pass/fail and manual demo screenshots/steps where useful;
- limitations and remaining acceptance gates;
- next dependency/credential needed; never ask for secrets in chat.
If blocked on external auth or permissions, continue safe unrelated tasks. No unverified release, no production deployment without owner decision.
