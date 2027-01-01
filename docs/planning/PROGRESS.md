# Progress log — single source of implementation status

**Current stage** — [Live intelligence verification](#live-intelligence) covers the feature branch, local test evidence and remaining owner checks. Earlier sections are historical.

| Item | State | Verified evidence |
|---|---|---|
| Product specifications | Complete | Markdown requirements, architecture, roadmap, backlog, UI, security and testing |
| Git repository | Complete | Local feature branch with implementation commits |
| Gemini dashboard | Verified (read-only) | Existing Free tier project and model limits, 2026-12-31; see docs/ai/API_ACCESS.md |
| Actual Gemini text inference | Not tested | Secure key injection + one synthetic request required |
| Gemini Live | Not tested | Live session eligibility and audio quality required |
| Telegram messaging | Tested with fixtures | Live owner authorization and private configuration pending |
| Telegram native calls | Not implemented | Dedicated account and bidirectional audio spike M3 |
| Local prototype | Verified locally | J-001–J-009, synthetic data and mock delivery |
| Read-only devices | Local only | J-017 signed Linux reports, dashboard enrollment and revocation |
| Native recovery | Local only | J-022 encrypted snapshot and paused restore with synthetic data |
| VPS deployment | Not started | M5; existing VPS, no paid resources |

## Current checkout

The current branch `feat/jarvis-local-recovery` contains the work from all previous feature branches. See [what changed](../../WHAT_I_DID.md) and [how to run it](../../WHAT_YOU_SHOULD_DO.md). The verified code checkpoint is `5df2844`.

## Active sprint
Sprint 1 verified on a clean local checkout. Sprint 2 offline testing is in progress. J-010 requires owner-authorized free-tier inference testing. No external services have been connected.

## Update template (append after each meaningful change)
- Date/time:
- Backlog ID(s):
- Branch / commit:
- Status: planned | in progress | implemented (untested) | verified | blocked
- Changes:
- Acceptance tests and exact command(s):
- Actual result / evidence:
- Remaining limitations or risks:
- Next step / owner-required action (if any):

Avoid marking mock tests as live integration verification; record both separately. When completing a milestone, write exact clean-start instructions and ensure docs/planning/BACKLOG.md and docs/planning/ROADMAP.md reflect true status. No keys, tokens, personal data or real transcripts in this file.

## First pass before review

- Branch `feat/jarvis-m1-core`. Commits `04350cc` scaffold and persistence, `3f125d6` API and dashboard, `386046e` policy and tests, `949cc3e` CI/containers, `a809f67` worker environment and chat history, `cef7a4a` setup docs, `a5b0eb5` migration and approval states, `efc0df0` process restart test.
- J-001/J-003: locked dependencies, CI, SQLite migrations; fresh and v1 upgrade tests passed.
- J-002/J-004: owner password session, CSRF header, task CRUD and timezone validation tested.
- J-005: durable local mock sink, transaction-based claims, unique deliveries, restart, expired lease, cancellation and recurrence tests passed. No external delivery is implemented.
- J-006/J-007: strict local task skill, deterministic chat and audit; unknown skills denied. Approval state expiry and replay tested with fixtures. No external action executor exists.
- J-008/J-009: memory CRUD/export, basic credential-pattern rejection and optional expiry filtering, connected dashboard and activity. Expired records are filtered from the list but are not automatically purged. Secret detection is heuristic.
- `make lint` passed Ruff, formatting, mypy and TypeScript checks. `make test` passed 10 tests with one Starlette/httpx deprecation warning. `cd apps/web && npm run build` passed.
- Chromium browser smoke passed against the real local API and built dashboard using an isolated SQLite database. Covered login, task cancellation, memory deletion and mobile chat.
- `docker build -t jarvis-local-check .` was interrupted during very slow base-image downloads. Container build and Compose runtime remain unverified.
- Setup and limitations are in [LOCAL_RUN.md](../operations/LOCAL_RUN.md). No push, deployment, paid resources or external messages.

## Review of the first prototype

- Rechecked baseline `342f4dd` with `make lint`, `make test` (10 passed) and `npm --prefix apps/web run build`. Found a port conflict, missing retries, a stale activity feed after 200 events, unbound approvals and expired records in memory export. Earlier evidence did not establish these behaviors.
- Added [work summary](../../WHAT_I_DID.md) and [owner checklist](../../WHAT_YOU_SHOULD_DO.md).
- J-001/J-002 — moved off occupied port 8000 to 18743. Verified launcher startup, owner login, worker delivery and shutdown against a temporary database. Added private password initialization, session reset on API restart, origin checks and safe validation errors. `make lint` and `make test` passed (12 tests).
- J-003–005 (after `0043a8b`) — split claim and delivery into guarded transactions. Tested a process exiting after a claim, concurrent attempts, stale workers, retry exhaustion/recovery, overdue repeats, stop, cancel and reschedule races. `make lint` and `make test` passed (18 tests). Only the local SQLite sink is enabled.
- J-006/J-008 (after `16c8393`) — implemented exact single-use owner approval for permanent memory deletion. Expiry applies to export, list and edit. Worker purges expired records. Added credential checks across memory fields and chat. `make lint` and `make test` passed (20 tests). The dashboard confirmation flow followed in J-009.
- J-007/J-009 (after `76caf69`) — added typed local reminder/list commands in three languages and transactional task + message persistence. Added latest-window activity and an authenticated SSE endpoint with replay. `make lint` and `make test` passed (23 tests), including unauthorized stream access, 250-event pagination, false tool results and malformed commands.
- J-009 (after `512435b`) — rebuilt the connected dashboard with a typed API client, live activity feed, online/offline recovery, last worker contact, edit/recurrence controls and memory approvals. `make lint` and `make browser` passed in Chromium 159. Checked login by keyboard, stop/resume, restart before and after delivery, exactly one local delivery, reschedule from Overview, cancel, offline/reconnect, memory edit/export/deny/delete, chat, logout and mobile navigation at 360/390/768px. Six sampled axe scans had no findings. Physical device and screen reader testing remain open.

- Clean checkout of `56ebd17` on Linux (Python 3.14.0, Node 24.1.0, Chromium 159). With local package caches and network installs disabled, `make setup`, `make lint`, `make test` (23 passed, one Starlette test client deprecation warning) and `make browser` passed. Also exercised `make init` via a terminal using an ephemeral password, checked permissions 0600, signed in and verified worker status through `make start`. GitHub-hosted CI has not been run.

## Sprint 2 offline preparation

- Started `feat/jarvis-m2-gemini-telegram` from `4b6b97b`. J-010 has an optional Google GenAI SDK probe, a fixed synthetic prompt, explicit free-tier and one-shot gates and safe response classification. Tested via `uv sync --frozen --extra gemini` and `.venv/bin/pytest -q` (33 passed, including 10 probe cases, HTTP transport mocked and sockets blocked for these cases). Migrating test dependencies to httpx2 resolved the earlier deprecation warning. No live call, paid fallback or project change. The project tier, model availability and real response still need the owner gate in [API access](../ai/API_ACCESS.md).
- J-012 after `552802e` — added a separate opt-in bot poller and command handler. Ran `.venv/bin/pytest -q tests/test_telegram.py` (16 passed). Synthetic HTTP tests covered exact owner and chat ID, rejected forwards/groups/stale updates, duplicate suppression after restart or bot token rotation, uncertain outcomes, pause, cancel and secret handling. No owner credentials used, no real updates consumed, no Telegram sends. See [bot limits](../integrations/TELEGRAM_VOICE.md).
- J-013 after `c4b6494` — added an opt-in one-time private notification path, separate from local delivery. Verified with synthetic owner messages and a mocked Bot API. Tests cover restart, deduplication, quiet hours, wrong owner, modified content, timeout, cancellation, edit, expiry, stop and explicit revocation. `make lint`, `make test` (60 passed including optional SDK tests) and `make browser` passed. No live receipt verified. A real test requires permission and a dedicated bot.
- J-001 Docker follow-up on `b6e08a5` — resolved the earlier incomplete build and verified `make compose-check` with Docker 29.10.2 and Compose 5.8.1. A private disposable Compose project passed UI serving, login with the generated hash, Africa/Casablanca time conversion, worker stop/start/restart, fresh heartbeat and one local delivery. The test removed its own containers, network and volume. No VPS deployment.
- J-011 partial after `344098f` — guarded the standalone J-010 diagnostic with SQLite reservations across restarts, a rolling minute/token budget, Pacific-time day boundary and a cooldown after 429. Settings displays local attempts and provider-reported usage. Tested simultaneous access, quota errors, configuration rejection, expiry, stop and no automatic retries with a synthetic SDK transport. `make lint`, `make test` (63 passed), `make browser` (seven sampled axe checks, zero findings) passed. The general cloud router remains pending J-010 live verification. Normal dashboard chat is local.

## Recheck on 2027-01-01

- On `feat/jarvis-m2-gemini-telegram` at `97ba9c3`, cloned locally with `git clone --no-hardlinks` and used cached packages with `UV_OFFLINE=1 UV_LINK_MODE=copy npm_config_offline=true`. Passed `make setup`, `make lint`, `make test` (63 passed) and `make browser` (seven axe scans with no findings). Also passed `make compose-check` on the same revision. No live credentials, real messages or remote environments used.
- Commit guide for the review and subsequent work

| Area | Local commit |
| --- | --- |
| J-001/002 private bootstrap | `0043a8b` |
| J-003–005 worker recovery | `16c8393` |
| J-006/008 exact approval and retention | `76caf69` |
| J-007/009 commands and event stream | `512435b` |
| J-009 responsive dashboard | `56ebd17` |
| J-010 diagnostic | `552802e` |
| J-012 private bot commands | `c4b6494` |
| J-013 optional reminder sends | `b6e08a5` |
| J-001 disposable Compose verification | `344098f` |
| J-011 diagnostic quota control | `97ba9c3` |

- J-013 follow-up after `1a8d7b4` — reproduced a quiet-hours bug where a pending Telegram notification disappeared from the bot's task list after local completion. Updated `/tasks` and `/cancel` to list and revoke deferred sends without changing delivery history. `.venv/bin/pytest -q tests/test_telegram.py` passed 23 cases, `make lint` and `make test` passed with 64 tests. Simulated transport only.

- J-012/013 after `b6d9c27` — added a private, expiring preview and **Send once** or **Keep local** callbacks. Database version 7 revokes prior unconfirmed sends and preserves local reminders. Tested sender, chat, bot and message binding, tampering, duplicate and expired presses, stop, policy changes, lost confirmation, migration and revocation. `.venv/bin/pytest -q tests/test_telegram.py` passed 40 cases. `make lint` and `make test` passed with 81 tests. The first browser run timed out waiting for edited memory text. Added an explicit check for the populated edit form and a successful PATCH. The subsequent production build and Chromium run passed all seven sampled axe checks. No real callback or message was sent.

- J-014 offline path after `959d104` — implemented separately enabled, read-only voice queries. The bot validates owner and media metadata before download. FFmpeg decodes bounded mono Ogg Opus input and PocketSphinx recognizes three English phrases. `make lint`, `make test` (105 passed), `make test-voice` (24 overlapping tests plus 5 generated-speech cases), `make browser` (seven axe checks, zero findings) and `make compose-check` passed. The speech cases exercised real local eSpeak NG generation, Opus encoding and decoding, recognition, text replies via simulated Telegram, an unrelated phrase and a duration violation. A separate timed run of the five optional cases took 3.24 s including startup with 96.5 MiB maximum child RSS on Linux. This figure does not measure a deployed VPS. No microphone, real recordings, live bot, model key or voice call. See [voice limits](../integrations/TELEGRAM_VOICE.md#j-014-optional-english-voice-queries).

- J-003 startup review after `676744b` — six connections opening each of 25 new test databases reproduced 5 failures in 150 starts. Another run isolated SQLite BUSY at WAL initialization. Added a bounded retry for that specific response. Repeating 150 starts produced zero failures. `.venv/bin/pytest -q tests/test_migrations.py` passed concurrent fresh migrations, read-only failure, bounded contention and rollback of an incomplete migration (4 tests). `make lint` and `make test` passed with 109 tests.

- J-010/012 after `a99d5ff` — added `make configure-gemini` and `make configure-telegram`. Restrict connector files to owner-only permissions, regular files and known fields. Refuse overwrites, symlinks and terminal fallback that echoes input. Verified in temporary pseudo-terminals with synthetic values through `python -m jarvis.configure` and each offline module entry point. No echo, mode 0600, no database created and no service contact. `.venv/bin/pytest -q tests/test_configure.py` passed eight cases. `make lint` and `make test` passed (117 tests).

## Independent device work

- J-017 on `feat/jarvis-m4-devices` from `4919652`. J-002 and J-006 are available locally. Live Gemini and Telegram tests still need separate authorization. Added the pairing API and a foreground Linux client. `.venv/bin/pytest -q tests/test_devices.py` passed five tests covering owner gates, concurrent claims, expiration, changed samples, signature validation, replay after migration, stale status, reconnect, revocation, permissions and core delivery while offline. `make lint` and `make test` passed with 122 tests. In a temporary directory, exercised `python -m jarvis.device_client pair`, `fingerprint` and `once` via a pseudo-terminal against a real loopback API. Verified hidden input, matching fingerprints, online status and rejection after revocation. Dashboard work follows. No remote transport, desktop control or persistent installation.

- J-017 dashboard after `8ee93d3` — added the Devices view, private code and fingerprint review, signed health display, revoke confirmation and activity history. `make lint`, `make browser` and `make compose-check` passed. Chromium used a temporary identity, checked a matching fingerprint, offline then online status, 360px layout, revocation cancellation and rejection of a report after confirmed revocation. Eight sampled axe scans returned no findings. The browser fixture removes its test identity. Tested only one Linux host.

- Clean clone of `9c267c7` passed cached offline `make setup`, `make lint`, `make test` (122 tests), `make test-voice` (29 tests, 5 additional) and `make browser` (eight sampled axe scans without findings).
- J-007/008 follow-up after `9c267c7` — the original product story for saving from chat still needed a draft. Added local review, discard, save and recall without copying private request text into messages. Added local health replies in English, French and Darija with an explicit remote-status limitation. `make lint`, `make test` (124 passed) and `make browser` passed. The browser opened a draft from Overview, discarded it, created another through Chat, verified its absence from chat history and found it through Recall before editing and deleting it.

## Local recovery rehearsal

- J-022, independent backup and restore checks on `feat/jarvis-local-recovery` from `5f8ad31`. Hosted deployment still depends on M2 and owner authorization. Added a [manual recovery guide](../operations/DEPLOYMENT.md#j-022-manual-recovery-for-the-native-local-app). A fixture with an interrupted claim and pending send initially exposed a row-format error in the in-memory copy. Corrected it and passed `.venv/bin/pytest -q tests/test_recovery.py` (3 cases), `make lint`, `make test` (127 tests) and `make test-voice` (29, 5 additional). Exercised both CLI entry points in a private temporary directory via hidden prompts. Verified committed WAL data, passphrase and tamper rejection, no overwrite, cancelled grants, no active device identities, one resumed local delivery and an unchanged active source. No real database accessed. Limits include 32 MiB, current schema, manual retention and no remote or container backup.

## Verification checkpoint on 2027-01-01

- Latest code on `feat/jarvis-local-recovery` at `5df2844`. The full native check ran in a separate `git clone --no-hardlinks` using `UV_OFFLINE=1 UV_LINK_MODE=copy npm_config_offline=true`. `make setup`, `make lint`, `make test` (127 passed), `make test-voice` (29 passed, 24 repeated and five additional) and `make browser` passed. Chromium exercised the connected app and eight sampled axe scans had no findings. Total distinct Python tests passed was 132. The Compose project also passed `make compose-check` and removed its temporary resources.
- In the fresh clone, used a private pseudo-terminal for `make init` and verified file mode 0600. Ran `make run`, signed in, created a synthetic reminder and observed a single local delivery. Stopped the app, ran `make backup` and `make restore`, then selected the new database with `JARVIS_DB` and ran `make start`. Signed in again, checked the worker, paused state and one delivery. No external services were enabled.
- `git diff --check main..HEAD` passed. Checked relative links and heading anchors in 24 Markdown files. Scanned the 76 tracked files and local commit changes for prohibited filenames and common credential patterns. No matches. These are heuristic checks.
- No hosted CI, live Gemini quota verification, real owner Telegram delivery, bidirectional calls, physical device or screen reader trials, cross-host pairing, AWS work or production deployment. J-010 and J-012 need owner authorization before live tests. Other backlog milestones retain their own gates.

| Follow-up | Commit |
| --- | --- |
| Deferred Telegram cancellation | `b6d9c27` |
| Owner confirmation buttons | `959d104` |
| Local English voice queries | `676744b` |
| Concurrent SQLite startup | `a99d5ff` |
| Private configuration | `4919652` |
| Linux enrollment and signed health | `8ee93d3` |
| Device dashboard | `9c267c7` |
| Memory drafts, recall and health queries | `5f8ad31` |
| Encrypted backup and paused restore | `5df2844` |

## Desktop experience

- Started `feat/jarvis-desktop-experience` at `35e10ce` from `feat/jarvis-local-recovery`. J-009 browser regression in [Actions run 53128307889](https://github.com/mraiess/Jarvis/actions/runs/53128307889) reached the assertion for Physics after HTTP 200. Reproduced a focus race on Chromium by selecting the fact before the next paint. The delayed subject focus sent the synthetic PATCH with subject CoursePhysics and value Math. Changed memory and task editing to focus on mount. The same reproduction sent Course and Physics. Added a regression check for retained selection, the PATCH body, the rendered record and a fresh authenticated GET. The timeout is unchanged. `npm run lint`, `npm run build` and `npm test` from apps/web passed with eight sampled axe scans. Hosted CI remains pending on this branch.

### J-014 / J-009 · optional read-only voice input

Added an authenticated, opt-in, bounded PCM endpoint for desktop clients. `make test` passed 128 tests, `make test-voice` passed 30 including generated speech through the endpoint and mypy passed. These suites overlap. No physical microphone, Telegram transport or general dictation was tested.

### J-009 · native client and time consistency

- Created the Tauri client with desktop controls, a separate API lifecycle and a bundled service-waiting page. On an isolated Linux X11 display with Openbox, the release executable went from that page to owner login after starting `python -m jarvis.local` with an isolated SQLite database. Created two synthetic reminders and listed the day. Minimize followed by Ctrl+Alt+J restored the window. Exercised the tray menu via its D-Bus interface including Settings, Close to tray, Show and Quit. Launching a second instance raised the first. After quitting, `/health/live` still returned OK. Tray appearance on physical desktops and Wayland shortcuts need review.
- WebKit displayed an upcoming reminder an hour later than the Python scheduler for the same timezone. Added an authenticated offset comparison, visible UTC fallback and Windows timezone data. The same Linux reminders now agree with their chat replies. `make lint`, `make test` (129 passed) and `make test-voice` (30 passed with overlap) ran locally.

### J-009 · conversation workspace

- Replaced the landing layout with a chat-first shell, compact rail, context, command palette, keyboard navigation and an event-driven voice orb. The browser, Tauri and Docker use the same frontend. Kept the existing task, memory, approval, device and Stop jobs contracts. The Docker build now copies only the required web inputs and excludes Rust output.
- `make browser` passed against real loopback services and temporary data, including memory PATCH and read-back, approvals, device revocation, offline recovery, worker restart, keyboard commands and logout. All 13 sampled axe scans had zero findings. Checked widths of 360, 390, 768 and 1440 px. Voice UI coverage uses a synthetic Chromium microphone, intercepted decoder failure and stub speech events. The Python suite exercises actual local recognition with generated speech.
- `make lint`, `make desktop-build`, Cargo format, Clippy with warnings denied, release tests and the Linux Debian package build passed. `make compose-check` passed with one delivery across worker restarts. Hosted Linux/Windows CI and device acceptance are pending.

### J-009 · native export review

The first WebKit export in an isolated Linux home without an XDG Downloads configuration placed an empty test JSON in the checkout. Removed that test file. The host now only accepts the exact JARVIS memory export URL, chooses unique filenames in Downloads/JARVIS, requires a private directory on Unix and reports failure if there is no usable location. Added a Git exclusion as a second precaution.

Rebuilt the release and Debian client. Both Rust tests passed, Clippy passed, and `make lint` and `make browser` passed again. In the native window, saved Course with Math, edited it to Physics and read back the exported JSON. Both fields matched and the earlier file was unchanged. The directory had mode 0700. Removing the temporary Downloads path for one test produced a visible failure and no file in the repository. Closing the client left the API healthy. All records and downloads in this check were synthetic.

## Cortex development

Branch `dev/jarvis-cortex` starts at `908c420`. [Actions 53135998942](https://github.com/mraiess/Jarvis/actions/runs/53135998942) passed core/browser and Ubuntu. Windows Clippy rejected the Unix-only mutable DirBuilder at main.rs:64. Scoped mutability to Unix. Local release Clippy with warnings denied and both Rust tests passed. Windows rerun pending.

### J-027 launch and opt-in startup

`make desktop` now uses the prepared checkout and checks a per-instance challenge before reconnecting. The detached API and scheduler use independent per-database process locks. App menu installation and opt-in startup are separate commands. Two Linux tests exercised real supervised startup/reconnect, rejection of a different database, exclusive locking and temporary shortcut creation/removal. Ruff and mypy passed. No login item installed on the owner account.

### J-029 storage prerequisite

Migration 10 adds stable memory, task and conversation graph identities and encrypted content before new capture surfaces write private text. Local suite passed 131 tests. Five recovery tests then passed including v1 archive migration, absence of marker text from database and WAL, missing keys and a paused restore with a fresh key directory. Browser smoke and Python tests isolate keys. Metadata such as dates, kinds and relationship IDs remains queryable. Existing plaintext exports remain outside application control.

### J-028 • Capture and delivery
Added owner-only capture, mixed date preview, presentation lock, grouped desktop alerts, occurrence acknowledgements and delivery trace. Focused pytest, Linux Rust build and Chromium smoke passed using fixtures. Native shortcut and popup behavior still needs review.

### J-029 • Graph contract
Stable nodes project the existing records. Confirmed edges alone expand local retrieval. Focused pytest passed for restart, approval deletion and cascading links, stale writes, multilingual retrieval, non-destructive proposals and digest-bound thread deletion. The semantic matcher uses a limited concept lexicon.

### J-029 • Integrated Cortex
Added the graph, projected 3D rotation, keyboard list, project and timeline controls, correction review, handoffs, follow-ups and named threads. A focused Chromium run verified capture preview, save, edit, four exact highlights, 3D toggle, list pin and opening approval review. Axe reported zero findings on the synthetic graph.

### J-030 • Sharing review and hold to talk
Optional one-turn Gemini text behind owner opt-in, recent same-key probe, one-use session preview and existing budgets. The normal composer remains local. Added Alt+Space with microphone level, release and Escape. Ruff and mypy passed and 19 focused tests passed with synthetic responses, including altered previews, replay and exhausted quota. No live call.

### J-031 • Phone acknowledgements
Bound actions to the private owner, bot, exact message, revision, random one-use choice and expiry. Done and 20-minute desktop snooze passed mocked Telegram tests, including replay and expiry. No bot polling or actual send.

### J-031 • Scheduler and daily planning
A dedicated coordinator accepts encrypted individual tasks. The PC commits the transfer hold before contacting it. Status is pulled explicitly. Two isolated SQLite databases and TestClient verified lost receipt handling, retries, owner isolation and one delivery. Added a sourced brief, an opt-in one-shot phone count, and editable demo rehearsal. Linux checks passed for 143 Python tests, 30 voice tests, lint, production build, and Compose including worker restart. Synthetic Linux X11 launch verified capture, Escape, the grouped popup, the inbox and presentation lock. Native testing exposed dropped keyboard focus during time preview, so the field now stays read-only during that request.

### J-027 • Review follow-up
Added explicit supervised-service shutdown and an owner login-start switch. The API only exposes them to the supervised loopback app. Unauthenticated shutdown and missing request headers were rejected in isolated process tests. The supervised server exited cleanly after the owner request. The Linux source launcher now uses the prepared environment directly.

### J-029 / J-030 • Source review
Provider answers expose the exact supplied sources through owner-selected links. The server writes no additional source text into the transcript and refuses client-created provider links. Changed sources are labelled and unavailable sources are omitted. Focused tests passed, including scope, disclosure replay and archived records. The browser rerun passed after correcting the two brief link labels.

### J-029 • Scoped handoffs and recovery
Thread drafts inherit their project. Recall previews exclude archived records. Expiry publishes deletion events. New tests cover linked tasks, subsequent project moves, deletion on expiry and restoring projects, pins and edges alongside the original text.

### J-031 • Isolation and synchronization
The optional coordinator refuses a database containing PC memories, messages or delegated tasks. Its phone interface declines chat and memory lookups. Status checks can repeat every minute while Tasks is visible after explicit selection. Delivery history now includes the time zone, job pause and worker heartbeat. Focused tests and the complete Chromium smoke passed.

### Cortex review build • final local checks

[Operator guide](../operations/CORTEX.md) · [Linux Cortex](../design/screenshots/linux-cortex.png) · [Native capture](../design/screenshots/linux-capture.png) · [Chromium](../design/screenshots/cortex.png) · [Rehearsal](../design/screenshots/rehearsal.png)

| Check | Observed result |
|---|---|
| `make lint` | Ruff check and format, mypy, TypeScript and Prettier passed |
| `make test` | 146 passed with synthetic provider and messaging paths, graph lifecycle and recovery, scoped handoffs, scheduler transfer, replay and startup tests |
| `make test-voice` | 30 passed including generated local audio. Counts overlap the Python suite |
| `make browser` | Production build and Chromium passed. Real local FastAPI, login, stream, offline recovery, reminder restart, memory edit, capture, rehearsal, map and list, project scope, keyboard, lock, sharing preview, named thread deletion, voice fixtures and logout. Reduced motion enabled. Zero automated axe findings on 15 views. Narrow checks at 768, 390 and 360 pixels |
| `make compose-check` | Disposable Compose project passed login, timezone, worker restart and one delivery. Test containers and volume removed |
| Linux native | Cargo fmt, release Clippy with warnings denied, two Rust tests and `npm --prefix apps/web run desktop:build -- --ci` passed. Launched the release in Xvfb/Openbox with an isolated profile. Verified sign-in, capture shortcut and Escape, mixed-language preview saved by Enter, grouped alerts, presentation lock with Stop jobs, Cortex search, four highlighted records and three links. Verified login-start toggle on and off in the temporary home, then Settings shutdown and closed loopback listener |
| Synthetic scale check | A single local Python process with 2,500 fixture records measured 64 ms for graph projection, 92 ms for recall and 159 ms for consolidation. Process peak RSS was 62 MiB. This excludes UI rendering and is not a production benchmark |

The Windows Clippy fix is in the development branch. Windows, a real desktop tray, Wayland, physical sleep/wake and audio, OS keyring interoperability, screen readers, the hosted CI matrix and live external services remain unverified. No account changes, paid calls, real notifications to third parties, deployment or merge. A provider's supplied sources do not establish answer correctness. The local concept vocabulary is intentionally small. No private fact synchronization is enabled. Native calls require their own milestone.

## Neural atlas development
Started from `dev/jarvis-cortex` at `ab33af8` on `feat/cortex-neural-atlas`. Preserve the original vault, the 2D map, List and mission rehearsal. Use isolated key directories and synthetic data.

J-032 added versioned, ordered references to authenticated event replay. Only existing, current nodes and confirmed edges survive replay. The desktop schema 13 archive restores through a temporary copy. Focused Ruff, mypy and 14 tests passed.

### J-032 · Atlas renderer
Added lazy WebGL2 rendering of seeded volumetric anatomy, real record rings, confirmed arcs, ordered activity, focus controls, keyboard orbit and 2D fallback. `JARVIS_SCREENSHOTS=<temporary-directory> make browser` passed in Chromium using SwiftShader, including 4 exact retrieval hits, 3D keyboard reset and pause, List pin and deletion review. Initial capture showed dark particle fringes. Visual tuning and scale measurements follow in J-035.

### J-036 · Local integration API
Schema 15 stores only a vault slot, test state and local limits. Explicit tests use one synthetic Gemini prompt. Key changes invalidate previews and verification. Snapshots reset integrations to offline. `uv run --frozen --extra gemini pytest -q tests/test_{integrations,cloud,gemini_probe,recovery}.py` passed 25 tests including SDK transport fixtures, persistence and backup exclusion. No live provider requests.

The authenticated setup dialog, offline skip, reloading, Settings re-entry, local-only key save, cancellation, removal and logout passed `make browser`. No key was present in browser storage. The connection button requires fresh owner confirmation. The free tier is never inferred from a successful reply.

### J-033 · Live Talking
`make browser` passed with synthetic Chromium capture, local synthesis callbacks, interruption, a real API recall followed by mocked playback, explicitly labeled demo, WebGL context loss, and logout. The mic streams RMS to the atlas and synthesis start/boundary events drive short level changes. The three existing offline commands retain their limits. Hardware, Gemini Live and telephone calls are unverified. Particle fringes were corrected by using an opaque WebGL surface.

### J-034 · Durable local execution
Schema 16 adds versioned mission plans, dependency records and audit history. The worker leases at most two read-only steps. Extract, rank, compare and chronology tools use explicit revision-bound evidence. The validator checks encrypted proofs and reconstructs results from current sources. `uv run --frozen --extra gemini pytest -q tests/test_{missions,atlas,recovery}.py` passed 16 tests, including simultaneous workers behind a barrier, crash lease recovery, retry exhaustion, Stop Jobs, plan supersession, cancellation, rejected output and evidence deletion.

Mission review, two-source execution to 100%, audit display and declining a scoped cloud question passed `make browser`. Ten mission/cloud tests passed. The optional one-use question is restricted to the completed plan version, exact goal and explicitly selected evidence. Autonomous workers have no provider or write permission.

### J-035 · Atlas profiling
The first software-rendered 10,000-node profile (with another browser running) averaged 3.4 FPS. Disabled multisampling, retained smooth particle shading and bounded background wiring per quality tier. Focused and traced paths remain intact. The standalone fixture checks stable positions, stale events, duplicate suppression, expiry, confirmation, draw calls and HTTP(S) isolation. See the atlas guide for measured results.

J-036 browser follow-up covered invalid credentials, successful testing and budget selection via intercepted integration endpoints, then real vault removal with an in-app confirmation. The backend filters direct credential echoes and returns allowlisted provider failures. `make lint`, `make test` (163 passed), `make test-voice` (30 passed) and `make browser` passed locally.

A relaunch test starts a new authenticated API lifespan with a stored synthetic slot. Tests also reject results from superseded probes and prevent provider errors or credential echoes reaching conversations or events. Version history now exposes previous verified weight and total after replanning. `make lint` and `make test` passed with 166 tests.

### J-035 · Linux desktop and browser verification

- `cd apps/web`, then `cargo fmt --manifest-path src-tauri/Cargo.toml --check`, `cargo clippy --manifest-path src-tauri/Cargo.toml --release --locked --all-targets -- -D warnings`, `cargo test --manifest-path src-tauri/Cargo.toml --release --locked` (two passed), `npm run desktop:build -- --ci`. The first compiler process was killed. The complete sequence passed with `CARGO_BUILD_JOBS=1`. This builds the release executable without an installer.
- Launched `PYTHONPATH=apps/api .venv/bin/python -m jarvis.desktop` under Xvfb/Openbox with a separate HOME, key directory, password, loopback port and synthetic SQLite file. Verified authentication, initial setup, offline skip, native 3D, 96 records, 88 links and relaunch without another setup prompt. Resizing initially cleared the static WebKit frame. Preserving the WebKit buffer and redrawing after resize corrected it. Verified a local lookup displaying eight sources and three confirmed links. No personal profile was opened.
- `make test-voice` passed 30 tests with fixtures. `make compose-check` passed owner login, timezone, supervised worker restart and one delivery in the throwaway Compose project. The production Vite build succeeds with a size advisory for the lazy Three.js chunk. Voice hardware and accessibility with an actual screen reader remain open.
- `cd apps/web && node atlas-demo.mjs /tmp/Cortex-Atlas-Demo.html --measure` reproduces the standalone fixture and measurements. HTTP(S) requests fail the check. See [measurements and limitations](../operations/NEURAL_ATLAS.md#offline-visual-demo-and-measurements). Native Windows, the owner's RTX 3050, live Gemini/free-tier eligibility, native calls, remote services and hosted CI have **not** been verified. No branch was published or merged.
- Final `make browser` passed with 19 axe scans reporting zero findings for the selected WCAG rules. The expanded 390 px navigation test exposed an atlas canvas over the mobile More menu. Fixed stacking, shortened the mobile atlas and verified toolbar visibility, navigation to Missions, reduced-motion orbit disabling and WebGL fallback. The final standalone HTML also passed a separate Chromium offline check for focus, reset, pause, stale activity and zero external requests.

## Autonomous project missions

Started `feat/jarvis-autonomous-agent` from the requested `2b27082`. [Baseline workflow](https://github.com/mraiess/Jarvis/actions/runs/53190315389). Local `make lint`, `make test` (166), `make test-voice` (30), release Rust checks and `npm run desktop:build -- --ci` passed on Linux.

All three baseline jobs passed, including Windows and Ubuntu desktop. J-037 started with allowlisted root handles and no-clobber output. `uv run --frozen --extra gemini pytest -q tests/test_agent_files.py` passed three tests including changed roots, traversal, hardlinks, symlinks, deadlines and exact read-back. Linux exercised locally.

J-037 typed registry covers inspection, documentation, literal search, selected records, synthesis and create-only delivery. Five focused file/tool tests passed, including injected document text, rejected tool names, out-of-scope fields, findings in priority order and only confirmed edges within the selection.

J-038 adds schema 17 for encrypted grants and checkpoints and extends the existing worker with versioned project plans. `uv run --frozen --extra gemini pytest -q tests/test_agent.py` passed eight tests. They create and read actual reports, recover a write after a simulated crash, reject a forged approval and unsafe outputs, replan once on evidence drift and check real Cortex trace IDs. The existing recovery and mission suites passed alongside the file and registry tests (20 tests).

J-039 uses the enrolled Gemini slot, shared quota ledger, one durable dispatch marker and the existing SDK transport. The provider receives the objective and permitted read-tool schema. The server owns tool arguments, acceptance checks and delivery. `uv run --frozen --extra gemini pytest -q tests/test_agent_provider.py` passed 13 tests including mocked SDK HTTP transport, quota, malformed plans, revocation and cancellation. No live request.

J-038 follow-up. Drafting now checks record metadata without invoking a tool. Approval and execution recheck revisions. Recovery can verify an existing file but never recreate a removed one. All 28 focused agent tests passed, including an archived selection between draft and approval.

J-038/J-040. Named tool completion events now accompany the revision-bound Cortex trace. Unsupported change requests are rejected and quoted literal searches can stand alone. All 29 focused tests passed. The isolated `make agent-demo` resumed a saved plan in a separate worker process and produced five findings, verifying the report digest and JSON citation. The CI matrix exercises this demo on Windows and Linux.

J-040. The desktop and browser share an objective composer, scoped approval, mission history, expandable criteria, live dependencies, pause/resume/cancel and a verified Markdown receipt. The existing Evidence plan and rehearsal workflows remain available. Chromium passed the real API and worker flow including Enter to approve, Chat navigation, pause/resume, preview equality, Cortex event and 360 px layout. The four new axe checks reported zero findings. Linux Tauri ran a synthetic review to completion in Xvfb. The 1,166-byte file matched the preview and SHA-256 receipt.

## Project agent verification

Branch `feat/jarvis-autonomous-agent` starts at `2b27082`. [Baseline CI](https://github.com/mraiess/Jarvis/actions/runs/53190315389) passed all three jobs before implementation. Use [branch CI](https://github.com/mraiess/Jarvis/actions/workflows/ci.yml?query=branch%3Afeat%2Fjarvis-autonomous-agent) to check the pushed revision separately.

| Local check | Observed result |
| --- | --- |
| `make lint` | Ruff, formatting, mypy, TypeScript and Prettier passed |
| `make test` | 195 passed, including 29 focused project agent cases |
| `make test-voice` | 30 passed using local fixtures |
| `make browser` with screenshot capture | Production build and Chromium smoke passed. All 23 axe scans returned zero findings. Vite retained its large-chunk warning. |
| `make compose-check` | Login, timezone, worker restart and one delivery passed in an isolated Compose project |
| `make agent-demo` | Separate worker resumed the plan, verified seven steps and produced five findings |
| Linux release | Cargo fmt, release Clippy with warnings denied, two Rust tests and `npm --prefix apps/web run desktop:build -- --ci` passed. A real Tauri WebKit window ran in an isolated Xvfb session. |

[Synthetic run](../design/screenshots/agent-linux-running.png) · [Native report](../design/screenshots/agent-linux-report.png) · [Guide and limitations](../operations/PROJECT_AGENT.md)

No interactive Windows session, physical accessibility review, owner project, live Gemini test, billing, remote delivery or deployment. The local planner covers a limited class of static project reviews. Verification covers the supported checks and delivery. Broader objectives remain outside the contract. Interface review remains pending. No merge.

J-037 Windows CI follow-up. The [first hosted demo](https://github.com/mraiess/Jarvis/actions/runs/53193283010) passed on Ubuntu but Windows blocked at the first scan with `unsafe_path`. Windows directory-entry metadata can return a zero hard-link count. The Windows scan now uses `os.lstat` before the existing handle-pinned recheck. Single-link, no-reparse and read-back requirements remain in effect. Ruff, mypy and all 29 focused tests passed locally. Check the branch CI link above for the rerun.

## Live intelligence

Baseline `2d51f51` passed [all five hosted jobs](https://github.com/mraiess/Jarvis/actions/runs/53193433208). The owner requested offline provider tests and synthetic audio only. No live inference, account inspection, physical microphone or speaker use.

J-010/J-011/J-039. Reproduced 10 failures out of 26 mocked cases with a synthetic SOCKS proxy. Added the supported HTTPX SOCKS extra, retained proxy policy for Gemini requests and tested the exact response marker plus STOP finish reason. Schema 18 stores receipt time, latency and HTTP status separately from account eligibility. Changing credentials invalidates the receipt. Revocation during planning prevents the returned plan from running. All 46 probe, integration, planner, migration and recovery tests passed under the synthetic SOCKS setting. No credential or prompt in the receipt.

J-025 transport. All 13 optional speech tests passed, including a generated English phrase streamed in chunks through PocketSphinx, origin/session checks, replay rejection, Stop Jobs, turn caps and mocked two-way PCM for three language settings. No language quality is implied by the network fixtures. The optional Gemini Live connection is disabled by default and refuses proxy configurations it cannot preserve. One connection is bounded by 60 seconds, three turns, ten input seconds per turn and fifteen output seconds total. Audio and transcripts are transient.

J-025 interface. `make browser` passed with the real loopback voice socket, fake Chromium microphone, local recognition and stubbed speech callbacks. The desktop controls are available in Chat and Cortex with the voice extra enabled. The [listening state](../design/screenshots/voice-stream.png) passed the automated accessibility scan. Physical routing and actual remote language quality remain untested.

J-041. Added capability discovery, record-only briefs, English, French and Darija objective patterns, two named public read adapters and local Calendar and Gmail metadata import adapters. Twelve new tests passed including zero requests on draft, exact approved URL, no redirects, changed and unavailable snapshots, unapproved model tools and multilingual report generation. HTTP transport was mocked. No mailbox, calendar account or live repository access.

J-025 hardening. On a mocked WebSocket, the installed Google SDK sent the reviewed model ID, manual activity controls and input/output transcription options. A missing setup acknowledgment now closes the stream before capture. Recheck permission before each outbound frame. All 40 voice tests passed, including the SDK transport and a fail-closed proxy case.

J-041 UI and evidence. Added discovery in Missions, explicit source choice and a preview of public network access. Agenda entries are ordered by due time in UTC. Briefs show up to three highlights per source with further excerpts below. Chromium exercised a synthetic French [calendar brief](../design/screenshots/calendar-brief.png), real voice WebSocket and the existing desktop flows. A previous run timed out during relogin. The browser test now waits for the lock acknowledgment, asserts HTTP 423 before reload and HTTP 200 after login. It passed with all 25 axe scans clean. The disabled-mic fixture uses an isolated system snapshot only during its assertion.

### Local regression evidence

- `make lint` passed Ruff, formatting, mypy, TypeScript and Prettier. `make test` passed 210 tests including the baseline suite. `make test-voice` passed 40 tests with generated speech and mocked Gemini traffic.
- `make browser` passed the production build and Chromium smoke with all 25 axe checks clear. Vite still reports a large-chunk warning. `make compose-check` passed login, timezone, worker restart and one delivery. `make agent-demo` completed the original seven verified steps and five findings.
- Linux release fmt, Clippy, two Rust tests and the Tauri CI build passed. The Linux Tauri app ran under Xvfb and completed a French mission over a fictional calendar export. No physical devices were used. Check the exact published revision in [branch CI](https://github.com/mraiess/Jarvis/actions/workflows/ci.yml?query=branch%3Afeat%2Fjarvis-live-intelligence) for cross-platform results.
- [Owner instructions](../operations/LIVE_INTELLIGENCE.md) cover the separate live gates. No Windows desktop interaction, live account eligibility, provider inference, physical speech, native calls, external messages or deployment. No merge.
