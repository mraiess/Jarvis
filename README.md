# JARVIS

A private desktop assistant with local reminders, named conversations, owner approvals and **Cortex**, a searchable graph of records on your PC. The Tauri and browser clients share React, TypeScript and a local FastAPI service. Local commands and recall work without a provider.

[What changed](WHAT_I_DID.md) · [Owner checklist](WHAT_YOU_SHOULD_DO.md) · [Cortex guide](docs/operations/CORTEX.md) · [Verification log](docs/planning/PROGRESS.md)

![Linux Tauri atlas with synthetic sources](docs/design/screenshots/linux-atlas.png)

[Atlas, setup and mission guide](docs/operations/NEURAL_ATLAS.md) · [Offline demo and benchmark](docs/operations/NEURAL_ATLAS.md#offline-visual-demo-and-measurements) · [Native recall](docs/design/screenshots/linux-atlas-recall.png) · [Mobile atlas](docs/design/screenshots/atlas-mobile.png) · [First launch](docs/design/screenshots/atlas-setup.png) · [Verified mission](docs/design/screenshots/atlas-mission.png)

[Quick capture](docs/design/screenshots/linux-capture.png) · [Browser map](docs/design/screenshots/cortex.png) · [Mission rehearsal](docs/design/screenshots/rehearsal.png) · [Earlier desktop gallery](docs/design/screenshots/linux-orb.png)

## Live intelligence

[Launch and validation guide](docs/operations/LIVE_INTELLIGENCE.md) · [Voice controls](docs/design/screenshots/voice-stream.png) · [Calendar brief](docs/design/screenshots/calendar-brief.png)

**Missions → Project agent** accepts selected English, French and Darija objectives. Use authorized projects, selected Cortex records and tasks or local Calendar and Gmail metadata snapshots. The optional public documentation and GitHub issue readers require configured destinations and an explicit review. Their HTTP checks use mocks.

On a prepared Linux checkout, `make run-voice` starts the local browser version with voice features. Choose **Voice session** in Chat or Cortex to use push-to-talk with English commands. The optional Gemini Live path stays disabled by default. Provider transport tests used mocks, and audio tests used synthetic input. Physical devices, account billing status and live language quality remain unverified.

## Try the project agent

Run `make agent-demo` with uv and Python 3.12–3.14. A synthetic project gets its own vault, reviewed scope and worker. The command prints the verified Markdown report and its local path. No API key is required.

For the interface, configure two [authorized directories](docs/operations/PROJECT_AGENT.md#desktop-or-browser), restart the local service and open **Missions → Project agent**. Ask for a project review, check the scope, then approve. JARVIS checks files, cites findings, rechecks evidence, creates one plaintext report and verifies its bytes. You can keep chatting during execution.

[Mission guide and limits](docs/operations/PROJECT_AGENT.md) · [Composer](docs/design/screenshots/agent-compose.png) · [Approval](docs/design/screenshots/agent-approval.png) · [Verified report](docs/design/screenshots/agent-report.png)

## Desktop and browser

Development branch `feat/jarvis-live-intelligence` builds on `feat/jarvis-autonomous-agent` at `2d51f51`. Check [hosted CI](https://github.com/mraiess/Jarvis/actions/workflows/ci.yml?query=branch%3Afeat%2Fjarvis-live-intelligence) for the exact commit. Windows interactive review remains open. No live provider, Telegram delivery, VPS deployment or native call was tested.

**Before upgrading an existing database**, back it up with the previous version and stop its worker. Read the [key storage and recovery notes](docs/operations/CORTEX.md#protect-an-existing-installation) before first launch. Private text is encrypted automatically during migration. The PC needs both the database and its key. Skip initialization when a working `.env` already exists.

### Linux

Install Python 3.12–3.14, uv, Node 24, npm and Make. Desktop builds also require stable Rust and the [Tauri Linux prerequisites](https://v2.tauri.app/start/prerequisites/) including WebKitGTK 4.1 and AppIndicator. From the checkout root, prepare and launch the desktop app.

```bash
make setup
make init
make desktop-build
make desktop
```

After preparation, use `make desktop` alone. For an application menu entry run `make install-desktop` once. The shortcut depends on the checkout staying in place. It opens the prepared release client and starts or reconnects to the verified local API and worker. **Settings → Start at login** is optional. The release executable alone and separately packaged clients still need a running backend.

For browser-only use, run `make setup` and `make init` on first use, then `make run`. Later, use `make start` with an existing build. Open [JARVIS on this PC](http://127.0.0.1:18743). A running desktop service already serves that address. Ctrl+C stops a foreground server.

### Windows

The following PowerShell steps are unverified on Windows. Install stable Rust with MSVC, [WebView2 and C++ build tools](https://v2.tauri.app/start/prerequisites/), Python 3.12–3.14, uv and Node 24. Start at the repository root.

```powershell
$env:PYTHONPATH = "apps/api"
uv sync --frozen --extra gemini
npm --prefix apps/web ci
uv run --frozen python -m jarvis.setup
npm --prefix apps/web run build
npm --prefix apps/web run desktop:build
.\.venv\Scripts\python.exe -m jarvis.desktop
```

For later launches set `PYTHONPATH` as above and repeat the final command. Append `install` to register a Start Menu launcher. Use `uv run --frozen python -m jarvis.local` for a foreground browser service after the web build.

### Using the window

- **Ctrl+J** opens capture. In the running desktop client **Ctrl+Alt+Space** opens a compact window. **Ctrl+Shift+L** locks the visible workspace. Settings can shut down the supervised API and worker separately from the desktop window.
- **Cortex** offers a volumetric WebGL 2 atlas, 2D fallback, keyboard-accessible List, project filters, a creation date cutoff and source inspection. Use **Recall** or type `/ask invoice` in Chat. **Find links** produces reviewable suggestions. See [the workflow guide](docs/operations/CORTEX.md#work-locally).
- **First launch** follows owner authentication. Choose **Skip · Use offline** or open the Gemini setup. Revisit **Settings → Manage integrations** for private key replacement, removal, explicit re-testing or offline selection. The [private setup guide](docs/operations/NEURAL_ATLAS.md#private-setup) describes the free-project check and local limits.
- **Missions → Evidence plan** runs an approved read-only evidence brief, comparison or timeline. Check revisions, dependencies, progress and evidence before considering any optional provider question. Rehearsal is separate.
- **Cloud preview** is optional. Sending requires explicit enrollment, a recent authorized diagnostic and a one-use preview. **Server handoff** is separately configured for individual tasks. Read the [sharing boundaries](docs/operations/CORTEX.md#optional-provider-boundary).

- **Ctrl+K** opens commands. Type to filter, use the arrow keys and Enter to select, or Escape to dismiss. **Ctrl+/** focuses the composer in Chat. **Ctrl+B** toggles the rail and **Ctrl+I** toggles desktop chat context. **Ctrl+1** through **Ctrl+9** select the original nine screens where the host allows it. Browsers may reserve some shortcuts.
- **Ctrl+Alt+J** raises the running native app where the desktop supports it. The tray offers Show, Settings, Close to tray and Quit. Closing quits by default. Close to tray applies for this session. If the tray is hidden, relaunching the client brings the existing window forward.
- **Stop jobs** pauses local delivery, cancels open approvals and revokes pending Telegram reminders. Closing the client leaves the worker running. Sign out before leaving a shared computer. Use Ctrl+C in the server terminal to stop the local API and worker.
- **Voice** is off by default. On Linux use `make run-voice` in place of `make run`, then click the microphone and grant access if desired. Speak “system status”, “list tasks” or “help me”. Click again to finish, or hold Alt+Space and release. Escape cancels. Up to ten seconds of microphone audio are processed at the API host without storage. Read aloud appears only for a local English system voice. The OS, browser and webview determine which features are available.
- **Time** uses the browser zone. If its current UTC offset disagrees with the backend, the client shows UTC in the footer and uses UTC for this page load. Review the zone displayed beside reminder entry.
- **Connection** defaults to IPv4 loopback port 18743. For another port, set `JARVIS_PORT` in both terminals. The desktop can start first and will wait for the health check. Keep the vault on this PC. The optional server uses a [separate scheduling endpoint](docs/operations/CORTEX.md#optional-scheduler-boundary).


See [local operations](docs/operations/LOCAL_RUN.md) for browser development, backup, recovery and scheduler checks.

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

Stack: React + TypeScript, FastAPI, SQLite, Docker Compose. Keep the private vault on the PC. The optional scheduler targets a 2 GiB server. No paid service or risky external action without appropriate authorization. Never commit secrets or private data.
