# JARVIS

A private, single-owner assistant for reminders, memory and local commands. The React and FastAPI prototype runs in the browser or a Tauri window. Chat uses deterministic local commands. Live model inference, Telegram delivery, calls and deployment remain unverified.

[What I built and reviewed](WHAT_I_DID.md) · [Your setup and test checklist](WHAT_YOU_SHOULD_DO.md) · [Verification log](docs/planning/PROGRESS.md)

![JARVIS in the Linux desktop client with fictional reminders](docs/design/screenshots/linux-orb.png)

[Conversation](docs/design/screenshots/linux-chat.png) · [Command palette](docs/design/screenshots/linux-commands.png) · [Memory](docs/design/screenshots/linux-memory.png) · [Compact view](docs/design/screenshots/compact.png) · [Offline view](docs/design/screenshots/offline.png) · [Mobile chat](docs/design/screenshots/chat.png)

## Desktop and browser

The desktop client uses Tauri 2 and the system webview. Run the API and worker separately so reminders keep running when the window closes. The browser and the desktop window both load the same React build from FastAPI. A packaged client still needs that backend.

### Linux

Use Python 3.12–3.14, uv, Node 24, npm, Make, stable Rust and the [Tauri Linux prerequisites](https://v2.tauri.app/start/prerequisites/). These include WebKitGTK 4.1 and AppIndicator. From the repository root, run the following in terminal one. Skip `make init` if you already have a configured `.env`.

```bash
make setup
make init
make run
```

Leave it running. Open [the browser client](http://127.0.0.1:18743) or launch the desktop client from a second terminal at the repository root.

```bash
make desktop
```

The first desktop run compiles Rust dependencies. For later starts, run `make start` in terminal one and `make desktop` in terminal two. To build without opening a window, use `make desktop-build`. The Linux executable is `apps/web/src-tauri/target/release/jarvis-desktop`. To package the client locally, run `npm --prefix apps/web run desktop:bundle -- --bundles deb`. Do not install a package built for a different distribution without checking its runtime dependencies.

### Windows

The Windows build and physical-device checks are pending. Install stable Rust with MSVC, the [Tauri Windows prerequisites](https://v2.tauri.app/start/prerequisites/) including WebView2 and C++ build tools, Python 3.12–3.14, uv and Node 24. In PowerShell from the repository root, skip the setup module if you already have a configured `.env`.

```powershell
$env:PYTHONPATH = "apps/api"
uv sync --frozen
npm --prefix apps/web ci
uv run --frozen python -m jarvis.setup
npm --prefix apps/web run build
uv run --frozen python -m jarvis.local
```

In a second PowerShell window at the repository root, run the following.

```powershell
npm --prefix apps/web run desktop
```

Use `npm --prefix apps/web run desktop:build` for a release executable or `npm --prefix apps/web run desktop:bundle -- --bundles nsis` for an unsigned installer. No signing keys are required by the app.

### Using the window

- **Ctrl+K** opens commands. Type to filter, use the arrow keys and Enter to select, or Escape to dismiss. **Ctrl+/** focuses the composer in Chat. **Ctrl+B** toggles the rail and **Ctrl+I** toggles desktop chat context. **Ctrl+1** through **Ctrl+9** select screens in navigation order where the host allows it. Browsers may reserve some shortcuts.
- **Ctrl+Alt+J** raises the running native app where the desktop supports it. The tray offers Show, Settings, Close to tray and Quit. Closing quits by default. Close to tray applies for this session. If the tray is hidden, relaunching the client brings the existing window forward.
- **Stop jobs** pauses local delivery, cancels open approvals and revokes pending Telegram reminders. Closing the client leaves the worker running. Sign out before leaving a shared computer. Use Ctrl+C in the server terminal to stop the local API and worker.
- **Voice** is off by default. On Linux use `make run-voice` in place of `make run`, then click the microphone and grant access if desired. Speak “system status”, “list tasks” or “help me”. Click again to finish, or press Escape to cancel. Up to ten seconds of microphone audio are processed at the API host without storage. Read aloud appears only for a local English system voice. The OS, browser and webview determine which features are available.
- **Time** uses the browser zone. If its current UTC offset disagrees with the backend, the client shows UTC in the footer and uses UTC for this page load. Review the zone displayed beside reminder entry.
- **Connection** defaults to IPv4 loopback port 18743. For another port, set `JARVIS_PORT` in both terminals. The desktop can start first and will wait for the health check. A future VPS can serve the same API and frontend over an owner-managed private tunnel terminating on that loopback port. No VPS connection, tunnel, public listener, credential or remote device command is configured here.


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

Stack: React + TypeScript, FastAPI, SQLite, Docker Compose. Existing 2 GiB Ubuntu VPS for core orchestration; optional local GPU worker for heavy inference. No paid service or risky external action without appropriate authorization. Never commit secrets or private data.
