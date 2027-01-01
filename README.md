# JARVIS

**A personal operating system for voice, memory and action.**

JARVIS is a private, single-owner assistant designed to understand goals, maintain context, plan work and securely coordinate a PC and VPS. In this local prototype, the worker must be running to process reminders. Hosting a persistent core on a VPS is a later milestone.

> **Sprint 1 runs locally.** Sprint 2 includes optional Gemini and Telegram adapters tested with synthetic responses. A Linux client can report read-only health on the same computer. Live inference, bot delivery, native calls and deployment remain unverified. See [local setup](docs/operations/LOCAL_RUN.md) and [progress](docs/planning/PROGRESS.md).

[What I built and reviewed](WHAT_I_DID.md) · [Your setup and test checklist](WHAT_YOU_SHOULD_DO.md)

## Run locally

Follow [LOCAL_RUN.md](docs/operations/LOCAL_RUN.md) for setup, commands and the restart demonstration.

## Specification and development
1. Open [CODING_PROMPT.md](CODING_PROMPT.md) and give it to your coding agent in the repository root.
2. Follow [EXECUTION_PLAN.md](docs/planning/EXECUTION_PLAN.md) and implement dependency-ready items in [BACKLOG.md](docs/planning/BACKLOG.md). Check current status before choosing the next item.
3. Record real results in [PROGRESS.md](docs/planning/PROGRESS.md). Read [AGENTS.md](AGENTS.md) for coding and security rules.

## Specification index
- [PROJECT.md](docs/product/PROJECT.md) — full specification index and first demo
- [PRODUCT.md](docs/product/PRODUCT.md) — capabilities, user stories and priorities
- [ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) — component boundaries and topology
- [MODEL_ROUTER.md](docs/ai/MODEL_ROUTER.md) — Gemini, voice model and optional local AI
- [API_ACCESS.md](docs/ai/API_ACCESS.md) — actual Free tier quotas and smoke-test gate
- [TELEGRAM_VOICE.md](docs/integrations/TELEGRAM_VOICE.md) — real inbound/outbound Telegram call research and test gates
- [SKILLS_AUTOMATION.md](docs/integrations/SKILLS_AUTOMATION.md) — missions, scheduler and secure desktop agent
- [DATA_API.md](docs/architecture/DATA_API.md) — data model, events, API contract
- [DESIGN_SYSTEM.md](docs/design/DESIGN_SYSTEM.md) — visual identity, tokens, layout
- [UX_UI.md](docs/design/UX_UI.md) — UI routes, states and interactions
- [SECURITY_PRIVACY.md](docs/operations/SECURITY_PRIVACY.md) — permission policy and privacy boundaries
- [DEPLOYMENT.md](docs/operations/DEPLOYMENT.md) — resource budget, backup and operations
- [TESTING.md](docs/operations/TESTING.md) — acceptance tests and release gates
- [DECISIONS.md](docs/architecture/DECISIONS.md) — architectural decisions and open questions
- [ROADMAP.md](docs/planning/ROADMAP.md) — milestones and release gates

## Product direction
| Module | Purpose |
|---|---|
| Brain | Flash-Lite by default, Flash for complex reasoning, verified tool use |
| Memory | Editable personal context, projects and preferences |
| Voice | Telegram voice notes, Gemini Live, true private calls after P2P proof |
| Autopilot | Durable reminders, jobs, missions and meaningful briefings |
| Hands | Secure paired device agent and scoped integration skills |
| Command center | Graphite/cyan UI with conversation, tasks, approvals, health, usage and STOP |

## Roadmap
1. Local mock-first working core: auth, chat, tasks, scheduler, memory and dashboard.
2. Gemini actual API access test, quota routing and Telegram messaging.
3. Native calls proof of concept and Gemini Live bridge.
4. Secure desktop agent and read-only integrations.
5. Mission mode, deployment and reliability tests.
6. Optional local models and advanced skills.

Stack: React + TypeScript, FastAPI, SQLite, Docker Compose. Existing 2 GiB Ubuntu VPS for core orchestration; optional local GPU worker for heavy inference. No paid service or risky external action without appropriate authorization. Never commit secrets or private data.
