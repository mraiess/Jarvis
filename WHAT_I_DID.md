# What I built and reviewed

JARVIS runs locally on the `feat/jarvis-m1-core` branch. The API, SQLite storage, background worker and React interface run on your computer. The chat provider uses local rules. A delivery is a recorded event in SQLite. It sends nothing to your phone.

## First implementation

| Area | What works | Where to look |
| --- | --- | --- |
| Access | Single-owner login, session cookie, logout and health checks | [API](apps/api/jarvis/api.py) |
| Reminders | Create, reschedule and cancel tasks. The worker records due occurrences. | [Core](apps/api/jarvis/core.py) |
| Chat | Structured reminder commands create real tasks | [Mock provider](apps/api/jarvis/brain.py) |
| Memory | Save, edit, forget and export entries | [Dashboard](apps/web/src/) |
| Operations | Locked dependencies, local build, CI configuration and Compose files | [Local setup](docs/operations/LOCAL_RUN.md) |

## Review

I reran the original 10 tests, lint checks and frontend build. They passed. I also found gaps in retry handling, approval verification, memory expiry and the documented port. The [progress log](docs/planning/PROGRESS.md) tracks the fixes and verification.

No live AI, Telegram, native calls, paired computers or public services are enabled. No changes have been pushed or deployed.

See [your checklist](WHAT_YOU_SHOULD_DO.md) for setup and a local demonstration.
