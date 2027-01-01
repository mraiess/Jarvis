# What I built and reviewed

## Live intelligence

I created `feat/jarvis-live-intelligence` from `2d51f51`. I reproduced the SOCKS failure and installed the supported HTTPX transport extra. Gemini text requests honor configured proxies. The wizard checks response completion, shows a diagnostic receipt and keeps billing eligibility separate. Mission grants recheck the active model and key before accepting late results.

I added short voice sessions to Chat and Cortex. Generated English speech exercised the real offline decoder. The Gemini SDK sent only synthetic traffic to mocked HTTP and WebSocket transports. Audio permissions, network authorization and output limits are separate. I did not use a personal key, physical microphone or speakers.

Missions now offer multilingual objective matching, summaries of selected evidence, UTC reminder agendas, local Gmail subject and Calendar event imports, and reviewed public read destinations. The API validates the approved source and produces a cited Markdown file. Public reads were mocked. No mailbox, calendar or phone account was connected.

[Verification results](docs/planning/PROGRESS.md#live-intelligence) · [Controls and owner checks](docs/operations/LIVE_INTELLIGENCE.md)

## Project agent

I extended the existing mission worker on `feat/jarvis-autonomous-agent` from `2b27082`. A project review now produces a prioritized, cited Markdown report. The local planner handles a bounded set of English objectives. An optional Gemini planner can choose permitted read steps and dependencies under a single grant. Its SDK calls were mocked. No real key, messages, paid services or deployment were used.

The owner approves the precise project, report path and optional evidence. The worker records encrypted checkpoints, runs up to two jobs at once, replans once on project drift, and verifies the output against current inputs. An interrupted write can only be reconciled with identical bytes. The desktop and browser show live steps, permission review, pause and cancellation, verified progress, a report preview and receipt. Cortex uses actual retrieval and tool events.

See the [runnable demo and screenshots](docs/operations/PROJECT_AGENT.md), [verification record](docs/planning/PROGRESS.md#project-agent-verification) and [technical boundaries](docs/architecture/ARCHITECTURE.md#project-missions).

## Neural atlas and mission execution

On `feat/cortex-neural-atlas` I kept the desktop and browser shell, added a real Three.js scene and connected the inspector, recall and local speech controls to existing APIs. I added version-bound evidence plans to the worker and the five-step integration flow to the authenticated workspace. I used only synthetic test records and mocked provider traffic. The supplied source archive was a reference. The working atlas renders actual local records.

See the [operator guide and benchmarks](docs/operations/NEURAL_ATLAS.md) and [verification log](docs/planning/PROGRESS.md). The earlier prototype notes below describe its original scope.

## Earlier Cortex prototype

I branched `dev/jarvis-cortex` from `908c420`. The earlier desktop and browser screens remain available. [Operator guide](docs/operations/CORTEX.md) · [Verification evidence](docs/planning/PROGRESS.md#cortex-development)

- Added a supervised checkout launcher, optional startup shortcut, graceful shutdown, global capture, presentation lock, grouped reminders, per-occurrence actions and reminder history.
- Encrypted private local content and added a portable encrypted recovery format. Cortex projects records into a durable graph with confirmed and inferred links, source inspection, handoffs, leads, conflict review and named threads.
- Added scoped offline recall, reviewable provider requests, answer source links and hold-to-talk. Added an isolated scheduler, encrypted individual transfers, Telegram acknowledgements, a morning brief and plan-only demo rehearsal.
- Verified Linux X11 with synthetic data, Chromium, local backend integration, backup recovery, lint, production builds and simulated provider and messaging boundaries. See [Linux map](docs/design/screenshots/linux-cortex.png) and [capture](docs/design/screenshots/linux-capture.png).
- The branch is local. Hosted CI, Windows, hardware voice and real network integrations remain unverified. No server was deployed. Native calls and proposals 07, 12, 14 and 16 remain deferred.

## Earlier desktop prototype

I created `feat/jarvis-desktop-experience` from `feat/jarvis-local-recovery` at `35e10ce`. It remains separate from main. [Launch instructions](README.md#desktop-and-browser) cover Linux, PowerShell and the browser.

- Chat opens first. Toggle the rail and context panel, search commands with Ctrl+K, or switch between [the orb](docs/design/screenshots/linux-orb.png) and [the conversation](docs/design/screenshots/linux-chat.png). Upcoming reminders, approvals and activity come from the authenticated API. [Mobile chat](docs/design/screenshots/chat.png) keeps input above the navigation bar.
- The orb is static when idle. Real microphone capture, pending requests, local speech callbacks and errors drive its other states. The optional recognizer only understands three English queries. No cloud dictation, continuous listening or automatic playback was added.
- The Tauri window uses system controls. I tested launch with the service both available and unavailable, sign-in, creating reminders, minimize and shortcut restore, second launch, tray settings, hide, show and quit. I exercised the menu through its D-Bus interface under X11. Quitting left the independent API healthy.
- I reproduced the memory edit failure from [GitHub Actions](https://github.com/mraiess/Jarvis/actions/runs/53128307889). A late focus callback turned Course into CoursePhysics while the fact stayed Math. The editor now sets focus during mount. The original timeout remains. The regression test checks the edited field, HTTP payload, rendered entry and persisted value.
- Tested [memory editing and export](docs/design/screenshots/linux-memory.png) in the native window. I found that WebKit could save downloads in the checkout if the user had no configured download path. Native exports now use unique filenames in Downloads/JARVIS, check the destination and report success or failure. I verified the JSON and the missing-folder error using a temporary home.
- On Linux, the webview and Python disagreed on Casablanca time by an hour. The client now uses a labeled UTC fallback when their current offsets differ. Future timezone rules still depend on up-to-date system data.
- The app continues to use the existing authenticated API. I added the optional bounded audio endpoint and clock comparison. No new native filesystem or execution commands are available to the web page. No remote device actions, deployment or credentials were added.

### Desktop review results

`make lint`, production frontend build, `make test` (129 passed), `make test-voice` (30 passed, overlapping), and `make browser` passed locally. Chromium exercised real API and worker workflows with synthetic records at 360, 390, 768 and 1440 pixels. Thirteen automated axe samples reported zero findings. Browser audio and playback events used fixtures. The decoder tests used generated English speech. `make compose-check` passed after excluding Rust output from the Docker build.

Linux Rust formatting, Clippy, two release tests, `make desktop-build` and Debian packaging passed. The unsigned package includes the desktop client. It still requires FastAPI. I did not install it system-wide. Windows, hardware audio, a physical tray, Wayland shortcuts, assistive technology and the new hosted CI jobs still need verification. This branch has not been pushed or merged.

## Earlier local prototype

JARVIS runs on your computer. Sign in, ask for a reminder, close the browser and leave the background worker running. At the scheduled time, the worker records the delivery in SQLite. You can check it under **Activity**. The default run sends nothing to a phone or cloud provider.

## What changed in the review

| Area | What I found | What I changed |
| --- | --- | --- |
| Setup | Another application already used port 8000. The old setup required three terminals. | Added [private password setup](apps/api/jarvis/setup.py) and [one launcher](apps/api/jarvis/local.py) on 127.0.0.1 port 18743. Existing configuration is preserved. |
| Access | Restarting with a different password could leave older sessions valid. | I now invalidate sessions when the API restarts, hide private fields in errors and check the login origin. |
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

The live provider checks and native calls remain open. I continued with [J-017](docs/integrations/SKILLS_AUTOMATION.md#j-017-local-linux-pairing) because it depends only on the local login and permission system.

The dashboard now pairs a local Linux client through a single-use code and fingerprint confirmation. It shows CPU count, load average and last contact. A stale connection hides the measurements. Revoking a device blocks further reports. The foreground client has no command execution or file access capability for the server.

## Local recovery

I added [encrypted manual backup and restore](docs/operations/DEPLOYMENT.md#j-022-manual-recovery-for-the-native-local-app) for small native Linux databases. A recovered copy starts paused. It keeps task and delivery history while dropping active sessions, outstanding approvals, pending Telegram sends and device registrations. I tested the process with fictional data, including a database with an open transaction. The original stayed active.

## Earlier recovery baseline checks

I tested commit `5df2844` from a clean local clone on Linux with cached packages and network installation disabled. The earlier Sprint 1 and Sprint 2 checkpoints are in the [evidence log](docs/planning/PROGRESS.md).

| Check | Observed result |
| --- | --- |
| `make setup` and `make lint` | Passed installation, Python lint and type checks, TypeScript and formatting |
| `make test` | 127 tests passed |
| `make test-voice` | 29 passed, including 24 already counted above and five extra speech cases. **132 distinct Python tests passed in total.** |
| [Chromium and production build](apps/web/browser-smoke.mjs) | Login, worker restart, one local delivery, cancellation, offline recovery, draft, recall, deletion decisions, device pairing, revocation and logout passed. Eight sampled axe accessibility scans reported no findings. I checked widths of 360, 390, 768 and 1440 pixels. |
| [Docker Compose](scripts/compose_check.py) | The disposable project served the dashboard, accepted login, handled Casablanca time and delivered one reminder across worker restarts. |
| Native recovery | I ran `make init`, `make run`, `make backup`, `make restore` and `make start` with an isolated database. The restored dashboard API showed exactly one prior delivery and paused jobs. |

## Boundaries

- Send recognizes local commands. Free-form answers require the gated cloud path. Calendar, native calls, remote device control and multi-step execution remain unavailable.
- Reminders use fixed intervals. After downtime, one delivery covers missed repetitions. While the PC is off, only a separately running scheduler can deliver the reminders it owns.
- Private SQLite fields are now encrypted. JSON exports contain plaintext. Credential detection is heuristic. Deleting a memory does not remove independent downloads.
- Physical devices, screen readers, hosted CI and remote hosting remain untested. All work stayed local. I did not push, merge, deploy, change accounts, buy resources or send external messages.

[Open your setup and test checklist](WHAT_YOU_SHOULD_DO.md)
