# Product requirements

## Target user and principles
Single owner managing studies, coding projects, freelance prospects, daily planning and devices. Useful first, cinematic second. Conversation should support Darija (including Latin/Arabic script), French and English; language switching should preserve context. Prefer text when voice is unavailable. No simulated action represented as real.

## Feature map
| Area | P0 (V1) | P1 (after V1) | P2 (advanced) |
|---|---|---|---|
| Brain | Chat, structured intents, tool selection, confirmation, citations | Multimodal files/images, planning | Multiple agents, long-running projects |
| Memory | User-editable facts, preferences and history | Retrieval, project memory, summaries | Local semantic search, forgetting controls |
| Voice | Telegram voice notes; push-to-talk prototype | Native Telegram call in/out; interruptions | Wake word via local agent, natural continuous conversation |
| Missions | Tasks, reminders, one-time/recurrent scheduler, history | Multi-step plans, check-ins, alerts | Parallel specialists, adaptive plans |
| Device | Heartbeats, online/offline indicators, read-only health | Approved local file and application actions | Browser/desktop skills, optional local AI |
| Integrations | Telegram and mock read-only skill | GitHub, calendar, Gmail via scoped OAuth | VPS monitoring, custom plugins |
| Dashboard | Chat, tasks, memory, status, settings, approvals | Voice UI, detailed timeline, operations | Mobile/PWA, custom themes, widgets |
| Operations | Logs, backup, quota guard, no default spending | Metrics, failure recovery | Advanced alerts and self-update review |

Native calls are a committed product direction, but availability is gated on real account/media proof. P1 is not a downgrade of the goal: V1 remains useful even if calls are blocked.

## User stories and acceptance
- **Conversation:** ask “chno 3ndi lyoma?”, receive a clear answer grounded in authorized tasks/calendar, or explicit notice if calendar isn't connected.
- **Memory:** say “remember my project deadline”. Store source/time/scope, show proposed memory or edit, retrieve later, and allow deletion. Do not silently save secrets.
- **Reminder:** create, reschedule, cancel and list one-time or recurring reminders. Correct time zone, no duplicate deliveries after retry.
- **Mission:** ask for a freelance opportunity search. Create plan, collect and cite evidence, propose drafts; sending requires approval for recipient/content.
- **Live voice:** initiate Jarvis call, answer on Telegram, speak naturally, interrupt output, hang up. Jarvis can call owner for opted-in events, never arbitrary numbers.
- **PC control:** ask to open an application; when paired online, present specific action (and approval if needed), run within owner-defined allowlist, report actual result. Offline: do not pretend success; queue only if user approves delayed action.
- **System health:** ask “VPS mazal khdam?”, show last verified heartbeat and system metrics with timestamps.
- **Morning brief:** brief tasks, milestones, pending applications, useful alerts; avoid unnecessary notifications and never invent access.
- **Admin:** inspect quota, connector scope, action history, disconnect/revoke access, pause all jobs or stop current action.
- **Language:** evaluate mixed Darija/FR/EN, including date/time phrases and colloquial commands.

## Modes
Focus: only urgent/approved notifications. Night: quiet by default, no ringing unless explicit urgent opt-in. Study: explain and quiz. Work: task/project dashboard; no automatic changes in school code. Custom preferences can override allowed behavior but cannot bypass hard security policy.

## Quality targets (measure before release)
Text acknowledgement normally <2 seconds in dashboard; model response latency measured separately; call speech interruption and quality benchmarked on target network. Core baseline RAM target <600 MiB excluding OS and temporary inference; no OOM under one active conversation/job. One well-tested owner flow beats many shallow demos.
