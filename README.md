# JARVIS

**A personal operating system for voice, memory and action.**

JARVIS is a private, single-owner assistant designed to understand goals, maintain context, plan work and safely coordinate a PC and VPS. The core stays available when the PC is off; local compute and device actions require an online paired PC.

> **Status:** specification complete; implementation, API access, native calls and deployment are not yet tested. This repository intentionally contains Markdown only.

## Start here

- [PROJECT.md](PROJECT.md) — full specification index and first demo
- [PRODUCT.md](PRODUCT.md) — capabilities, user stories and priorities
- [ARCHITECTURE.md](ARCHITECTURE.md) — components and deployment boundaries
- [MODEL_ROUTER.md](MODEL_ROUTER.md) — Gemini, voice model and optional local AI
- [TELEGRAM_VOICE.md](TELEGRAM_VOICE.md) — real inbound/outbound Telegram call research and test gates
- [SKILLS_AUTOMATION.md](SKILLS_AUTOMATION.md) — missions, scheduler and secure desktop agent
- [DATA_API.md](DATA_API.md) — data model, events, API contract
- [UX_UI.md](UX_UI.md) — command center design
- [SECURITY_PRIVACY.md](SECURITY_PRIVACY.md) — permission policy and privacy boundaries
- [DEPLOYMENT.md](DEPLOYMENT.md) — resource budget, backup and operations
- [TESTING.md](TESTING.md) — acceptance tests and release gates
- [DECISIONS.md](DECISIONS.md) — architectural decisions and open questions
- [ROADMAP.md](ROADMAP.md) — milestones
- [BACKLOG.md](BACKLOG.md) — implementation work (J-001–J-026)
- [AGENTS.md](AGENTS.md) — coding agent contribution rules

## Product direction

| Module | Purpose |
|---|---|
| Brain | Gemini-first reasoning and verified tool use with configurable models |
| Memory | Editable personal context, projects and preferences |
| Voice | Telegram voice notes and true private calls (native P2P feasibility spike required) |
| Autopilot | Durable jobs, reminders, missions and meaningful briefings |
| Hands | Secure paired device agent and scoped integration skills |
| Command center | Conversations, task status, approvals, health, usage and emergency stop |

## Roadmap

1. Specification and repo setup.
2. Local mock-first working vertical slice: auth, chat, tasks, scheduler, memory and dashboard.
3. Gemini free-tier access verification and Telegram messaging.
4. Native voice calls proof of concept and Gemini Live bridge.
5. Secure desktop agent and read-only integrations.
6. Mission mode, deployment and reliability tests.
7. Optional local models and advanced skills.

Initial stack: React + TypeScript, FastAPI, SQLite and Docker Compose. Existing 2 GiB Ubuntu VPS for core orchestration; optional local GPU worker for heavy inference. No paid service, external side effect or destructive command without appropriate authorization. Never commit secrets or personal data.

**Next:** start J-001 in [BACKLOG.md](BACKLOG.md) when implementation is authorized.
