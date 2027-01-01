# What I built and reviewed

JARVIS runs on your computer. Sign in, ask for a reminder, close the browser and leave the background worker running. At the scheduled time, the worker records the delivery in SQLite. You can check it under **Activity**. Nothing goes to a phone or cloud provider.

## What changed in the review

| Area | What I found | What I changed |
| --- | --- | --- |
| Setup | Another application already used port 8000. The old setup required three terminals. | Added [private password setup](apps/api/jarvis/setup.py) and [one launcher](apps/api/jarvis/local.py) on 127.0.0.1 port 18743. Existing configuration is preserved. |
| Access | Restarting with a different password could leave older sessions valid. | Clear sessions on API restart, protect validation responses and check login origin. |
| Scheduling | A claim and delivery were in the same transaction. Tests could not prove recovery between them. | [The worker](apps/api/jarvis/core.py) now commits a 30-second lease, checks ownership before delivery and retries temporary failures up to three times. |
| Chat | Creating a reminder required JSON. | Added [local commands](apps/api/jarvis/brain.py) in English, French and Darija. Unexpected commands and false tool results cannot create a task. |
| Privacy | Expired memories remained exportable. Forget deleted immediately. | Expired facts disappear from exports and the worker purges them. [Deletion requests](apps/api/jarvis/approvals.py) require approval of the exact entry within five minutes. |
| Dashboard | Activity stopped advancing after 200 events. Rescheduling from Overview did not open an editor. | Added [live activity](apps/api/jarvis/events.py), worker status, offline recovery, working rescheduling, repeat controls, memory export and mobile navigation. |

## How I checked it

The revised Sprint 1 branch is `feat/jarvis-m1-core`. A fresh local clone passed setup, lint, type checks, 23 Python tests and the production web build. The [Chromium test](apps/web/browser-smoke.mjs) starts its own API and worker using synthetic data. It verified one local delivery across worker restarts, cancellation, deletion approval and denial, offline recovery and sign-out.

Automated accessibility checks reported no findings on six sampled views. I checked layouts at widths of 360, 390, 768 and 1440 pixels. Physical devices, screen readers and remote hosting remain untested. The Python test client emitted a deprecation warning. See the [evidence log](docs/planning/PROGRESS.md) for commands, commit references and later checks.

## Boundaries

- Chat recognizes specific local commands. Free-form reasoning, calendar access, voice, paired computers and multi-step missions are unavailable.
- Reminders use fixed intervals. After downtime, one delivery covers missed repetitions. A stopped computer cannot deliver a reminder.
- Local storage and exports contain plaintext. Credential detection is heuristic. Deleting a memory does not remove independent downloads.
- I kept the work local. No push, merge, deployment, account change, paid resource or external message.

[Open your setup and test checklist](WHAT_YOU_SHOULD_DO.md).

## Sprint 2 preparation

On `feat/jarvis-m2-gemini-telegram`, I added an [optional Gemini diagnostic](docs/ai/API_ACCESS.md). Ten offline tests exercise configuration, consent, the synthetic request, error handling and reply verification. The updated test dependencies also resolved the earlier deprecation warning. Real inference remains untested and the app still uses the local provider.

The [Telegram command adapter](docs/integrations/TELEGRAM_VOICE.md) is separate from normal startup. Synthetic tests covered rejecting other senders, repeated updates, delivery uncertainty and owner commands. No bot token was used and no real message was sent.
