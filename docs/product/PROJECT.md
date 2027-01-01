# JARVIS — Product and engineering specification

**Status** — The local mock prototype is available. See [progress](../planning/PROGRESS.md) for the tested subset of these requirements.

Jarvis is a private personal assistant that understands goals, maintains memory, plans and executes approved tasks, speaks naturally, and works continuously even if the owner's personal computer is offline. It should eventually feel like a personal operating system rather than a chat widget.

## Agreed direction
- Hybrid voice + text + autonomous task assistant, with a futuristic but practical command center.
- Gemini Flash-Lite is the primary/default AI for V1; Flash is reserved for complex reasoning and Gemini Live 1 is the candidate for calls. Start with eligible free API quotas, no paid billing enabled. Ollama/local model remains optional.
- Telegram is the mobile channel. Native inbound/outbound Telegram calls are an explicit goal; a normal bot cannot perform them. Test a separate, authorized Telegram user account with an MTProto media adapter.
- Existing AWS Ubuntu x86_64 t3.small (2 vCPU, 2 GiB RAM, 20 GiB disk) is the deployment target for core orchestration. Personal RTX 3050 8 GB PC is an optional worker; physical PC cannot be controlled when powered off.
- All actions are scoped, auditable, cancellable, and approval-gated where needed. No extra paid service by default.

## Specification map
| Document | Purpose |
|---|---|
| [EXECUTION_PLAN.md](../planning/EXECUTION_PLAN.md) | Detailed sprint-by-sprint execution playbook |
| [CODING_PROMPT.md](../../CODING_PROMPT.md) | Copy-ready coding agent bootstrap |
| [PROGRESS.md](../planning/PROGRESS.md) | Current implementation status and evidence log |
| [API_ACCESS.md](../ai/API_ACCESS.md) | Verified free-tier quotas and actual API smoke-test gate |
| [DESIGN_SYSTEM.md](../design/DESIGN_SYSTEM.md) | Explicit visual design system and layout |
| [PRODUCT.md](PRODUCT.md) | Features, user stories, priority, success criteria |
| [ARCHITECTURE.md](../architecture/ARCHITECTURE.md) | Components, boundaries, event flow and repository layout |
| [MODEL_ROUTER.md](../ai/MODEL_ROUTER.md) | Gemini, Live, local fallback, quotas and evaluation |
| [TELEGRAM_VOICE.md](../integrations/TELEGRAM_VOICE.md) | Bot messaging and native call proof of concept |
| [SKILLS_AUTOMATION.md](../integrations/SKILLS_AUTOMATION.md) | Skills, mission planner, persistent scheduler, desktop agent |
| [DATA_API.md](../architecture/DATA_API.md) | Data model, REST contracts, events and state machine |
| [UX_UI.md](../design/UX_UI.md) | Interface, states, accessibility and flows |
| [SECURITY_PRIVACY.md](../operations/SECURITY_PRIVACY.md) | Threat model, approvals, secrets, privacy |
| [DEPLOYMENT.md](../operations/DEPLOYMENT.md) | Local/VPS deployment and practical operating constraints |
| [TESTING.md](../operations/TESTING.md) | Verification plan and release gates |
| [ROADMAP.md](../planning/ROADMAP.md) | Milestones, dependencies and definition of done |
| [BACKLOG.md](../planning/BACKLOG.md) | Ordered implementation work with IDs and acceptance criteria |
| [DECISIONS.md](../architecture/DECISIONS.md) | Agreed decisions, open questions, research sources |
| [AGENTS.md](../../AGENTS.md) | Instructions for all coding agents |

## V1 target demonstration
Owner asks in Darija, French or English: “Jarvis, tomorrow at 09:00 remind me to check applications and prepare a summary.” Jarvis confirms the schedule in local time, persists the job, runs it after a service restart (even with PC offline), reads only authorized sources, and sends a factual result or clear limitation through Telegram. The dashboard shows the job and delivery status. No unapproved external communications or false completion.

## Non-goals for the first release
General unrestricted tool execution, guaranteed free unlimited external model availability, control of an offline PC, public multi-tenant or always-listening surveillance, autonomous purchases, handling emergency calls, or training foundation models.
