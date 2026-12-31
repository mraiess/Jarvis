# JARVIS

**A personal operating system for voice, memory and action.**

JARVIS is a private, single-owner assistant designed to understand goals, maintain context, plan work and securely coordinate a PC and VPS. The core stays available when the PC is off; local compute and device actions require an online paired PC.

> **Status:** specification complete. Repository contains Markdown only; code, real Gemini inference, native calls and deployment are untested. The existing Gemini Free tier dashboard and quotas were verified on 2026-12-31.

## Start implementing
1. Open [CODING_PROMPT.md](CODING_PROMPT.md) and give it to your coding agent in the repository root.
2. Follow [EXECUTION_PLAN.md](EXECUTION_PLAN.md) and implement dependency-ready items in [BACKLOG.md](BACKLOG.md), starting J-001.
3. Record real results in [PROGRESS.md](PROGRESS.md). Read [AGENTS.md](AGENTS.md) for coding and security rules.

## Specification index
- [PROJECT.md](PROJECT.md) — full specification index and first demo
- [PRODUCT.md](PRODUCT.md) — capabilities, user stories and priorities
- [ARCHITECTURE.md](ARCHITECTURE.md) — component boundaries and topology
- [MODEL_ROUTER.md](MODEL_ROUTER.md) — Gemini, voice model and optional local AI
- [API_ACCESS.md](API_ACCESS.md) — actual Free tier quotas and smoke-test gate
- [TELEGRAM_VOICE.md](TELEGRAM_VOICE.md) — real inbound/outbound Telegram call research and test gates
- [SKILLS_AUTOMATION.md](SKILLS_AUTOMATION.md) — missions, scheduler and secure desktop agent
- [DATA_API.md](DATA_API.md) — data model, events, API contract
- [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) — visual identity, tokens, layout
- [UX_UI.md](UX_UI.md) — UI routes, states and interactions
- [SECURITY_PRIVACY.md](SECURITY_PRIVACY.md) — permission policy and privacy boundaries
- [DEPLOYMENT.md](DEPLOYMENT.md) — resource budget, backup and operations
- [TESTING.md](TESTING.md) — acceptance tests and release gates
- [DECISIONS.md](DECISIONS.md) — architectural decisions and open questions
- [ROADMAP.md](ROADMAP.md) — milestones and release gates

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
