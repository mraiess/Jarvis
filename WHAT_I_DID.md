# What I built and reviewed

JARVIS runs on your computer. Sign in, ask for a reminder, close the browser and leave the background worker running. At the scheduled time, the worker records the delivery in SQLite. You can check it under **Activity**. The default run sends nothing to a phone or cloud provider.

## What changed in the review

| Area | What I found | What I changed |
| --- | --- | --- |
| Setup | Another application already used port 8000. The old setup required three terminals. | Added [private password setup](apps/api/jarvis/setup.py) and [one launcher](apps/api/jarvis/local.py) on 127.0.0.1 port 18743. Existing configuration is preserved. |
| Access | Restarting with a different password could leave older sessions valid. | Clear sessions on API restart, protect validation responses and check login origin. |
| Scheduling | A claim and delivery were in the same transaction. Tests could not prove recovery between them. | [The worker](apps/api/jarvis/core.py) now commits a 30-second lease, checks ownership before delivery and retries temporary failures up to three times. |
| Chat | Creating a reminder required JSON. | Added [local commands](apps/api/jarvis/brain.py) in English, French and Darija. Chat now opens memory drafts for review and can report local health. Recognized memory commands stay out of chat history. |
| Privacy | Expired memories remained exportable. Forget deleted immediately. | Expired facts disappear from exports and the worker purges them. [Deletion requests](apps/api/jarvis/approvals.py) require approval of the exact entry within five minutes. |
| Dashboard | Activity stopped advancing after 200 events. Rescheduling from Overview did not open an editor. | Added [live activity](apps/api/jarvis/events.py), worker status, offline recovery, working rescheduling, repeat controls, memory export and mobile navigation. |

## Sprint 2 work

The Sprint 2 branch `feat/jarvis-m2-gemini-telegram` includes Sprint 1 and these optional components. None starts with the dashboard. I added [private setup prompts](apps/api/jarvis/configure.py) and checked both disconnected entry points using synthetic credentials.

| Component | What works in tests | What remains unverified |
| --- | --- | --- |
| [Gemini diagnostic](docs/ai/API_ACCESS.md#j-010-local-probe) | One fixed prompt through the SDK with a simulated HTTP response. Local request budgets survive restarts and quota errors trigger a cooldown. | Current account eligibility, actual inference and cloud chat |
| [Telegram commands](docs/integrations/TELEGRAM_VOICE.md#j-012-command-adapter) | Private owner filter, duplicate suppression and command replies against a simulated Bot API | Real owner enrollment and delivery |
| [Telegram reminders](docs/integrations/TELEGRAM_VOICE.md#j-013-optional-private-reminders) | One-use approval buttons, quiet hours, revocation and separate local and Telegram outcomes. Unconfirmed sends stay visible without automatic retries. | Receipt on a phone |
| [Short voice notes](docs/integrations/TELEGRAM_VOICE.md#j-014-optional-english-voice-queries) | Actual local recognition of three generated English phrases with text replies through a simulated bot | Real phone audio, general dictation, other languages and spoken replies |

## Device pairing

The latest local branch is `feat/jarvis-local-recovery`. It includes the reviewed prototype and the Sprint 2 work. The live provider checks and native calls remain open. I continued with [J-017](docs/integrations/SKILLS_AUTOMATION.md#j-017-local-linux-pairing) because it depends only on the local login and permission system.

The dashboard now pairs a local Linux client through a single-use code and fingerprint confirmation. It shows CPU count, load average and last contact. A stale connection hides the measurements. Revoking a device blocks further reports. The foreground client has no command execution or file access capability for the server.

## Local recovery

I added [encrypted manual backup and restore](docs/operations/DEPLOYMENT.md#j-022-manual-recovery-for-the-native-local-app) for small native Linux databases. A recovered copy starts paused. It keeps task and delivery history while dropping active sessions, outstanding approvals, pending Telegram sends and device registrations. I tested the process with fictional data, including a database with an open transaction. The original stayed active.

## How I checked it

The reviewed Sprint 1 branch `feat/jarvis-m1-core` passed 23 Python tests. On the Sprint 2 branch at `97ba9c3`, I repeated setup from a clean clone with offline package caches. Lint, type checks, 63 Python tests and the production web build passed. The [Chromium test](apps/web/browser-smoke.mjs) verified keyboard login, one local delivery across worker restarts, cancellation, deletion approval and denial, offline recovery and sign-out.

Seven automated accessibility scans reported no findings. I checked layouts at widths of 360, 390, 768 and 1440 pixels. A separate [Docker Compose check](scripts/compose_check.py) verified login, timezone conversion, worker restarts and a single delivery in a disposable project. See the [evidence log](docs/planning/PROGRESS.md) for commands, commits and subsequent checks.

## Boundaries

- Chat recognizes specific local commands. Free-form reasoning, calendar access, native calls, remote device control and multi-step missions are unavailable.
- Reminders use fixed intervals. After downtime, one delivery covers missed repetitions. A stopped computer cannot deliver a reminder.
- Local storage and exports contain plaintext. Credential detection is heuristic. Deleting a memory does not remove independent downloads.
- Physical devices, screen readers, hosted CI and remote hosting remain untested. All work stayed local. I did not push, merge, deploy, change accounts, buy resources or send external messages.

[Open your setup and test checklist](WHAT_YOU_SHOULD_DO.md)
