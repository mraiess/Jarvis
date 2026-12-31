# JARVIS

A personal, privacy-first assistant that can understand requests, remember context, organize work and safely connect to a computer or server.

> Status: planning / early concept. Nothing is deployed or connected yet.

## Product vision

- A single command center for conversations, tasks, reminders, memory and device status.
- Natural voice interaction (push-to-talk first, optional wake word later).
- A lightweight server that can run scheduled tasks even when the personal computer is offline.
- A paired desktop agent that can inspect system health and execute explicitly permitted local actions when online.
- Optional integrations for GitHub, calendar, email and messaging, with scoped access and approval before sensitive or external actions.

## Proposed architecture

| Component | Initial direction |
|---|---|
| Dashboard | React + TypeScript, responsive, dark command-center UI |
| Core API | Python + FastAPI, structured tool registry and policy layer |
| Persistence | SQLite initially; migrations and backups |
| Scheduler | Persistent jobs, retries, execution history |
| Desktop connector | Small opt-in agent with an outbound authenticated connection |
| AI | Provider-agnostic adapter; local or explicitly configured remote model |
| Voice | Push-to-talk, speech-to-text and text-to-speech; local processing when practical |
| Deployment | Docker Compose, lightweight server target; no GPU required for the core |

Server and local agent are separate: the server stays reachable, but cannot operate a powered-off PC. Model inference and heavy voice processing should not be hosted on a 2 GB VPS.

## Proposed roadmap

- [ ] M0 — Decide the scope and the visual identity.
- [ ] M1 — Dashboard, conversations, tasks, memory, health checks and a mock model adapter.
- [ ] M2 — Real model adapter, voice, persistent scheduler and user-approved tool execution.
- [ ] M3 — Secure PC pairing, read-only telemetry and a small allowlist of actions.
- [ ] M4 — Optional integrations, notification channels and proactive summaries.
- [ ] M5 — Deployment, backups, tests, security review and resource monitoring.

## Safety and cost boundaries

- No secrets, tokens, private keys or personal memory in Git.
- No arbitrary model-generated shell commands or unattended privileged execution.
- Pair devices explicitly; authenticate each request and use short-lived credentials.
- Default to read-only actions; preview and approve sensitive writes, external messages and purchases.
- Store minimal data locally; allow inspection, correction and deletion of memory.
- Keep an audit log, a stop switch, spending limits and an offline mode.
- No paid service or resource provisioning by default.

## Open decisions

1. Desktop-style control center, conversational assistant, or a balanced hybrid?
2. Which first platform: web dashboard, desktop client, or mobile messaging?
3. Which capabilities should be in the first working prototype?
4. Which languages and voice personality should be supported?

This proposal is deliberately modular so the project can evolve as these decisions are made.
