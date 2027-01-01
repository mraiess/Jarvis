# Run a project mission

For multilingual objectives, selected-record briefs, schedule ordering and approved sources, see [live intelligence](LIVE_INTELLIGENCE.md#try-a-multilingual-mission). The original project review remains available.

## Offline acceptance demo

From the repository root, run `make agent-demo` or `uv run --frozen python scripts/agent_demo.py`. Python 3.12–3.14 and uv are required. The demo uses the real FastAPI handlers through an in-process client, an isolated SQLite vault, and a second Python worker process. It grants access only to a temporary copy of [Studio](../../examples/Studio) and a separate empty report directory. It introduces one invalid JSON file. No desktop login, paid account, or model is needed.

Watch the verified units increase. The demo checks the output digest and a line citation before printing the report and its path. The temporary directory remains for inspection. It contains a disposable synthetic database, key directory, project and Markdown report. Remove that demo directory when finished.

## Desktop or browser

Follow [first-time setup](../../README.md#desktop-and-browser). Use **Settings** to stop a previously supervised local service before changing its folders. Closing a window can leave the service running. In a Linux checkout with dependencies installed and an initialized account, run the following.

```bash
export JARVIS_AGENT_PROJECTS="$PWD/examples/Studio"
export JARVIS_AGENT_OUTPUTS="$HOME/JarvisReports"
mkdir -p -m 700 "$JARVIS_AGENT_OUTPUTS"
make desktop-build
make desktop
```

For a foreground web session, use the same exports and `make run` instead of the last two commands. Open [localhost](http://127.0.0.1:18743). The desktop service also serves this page.

For a prepared Windows checkout and release build, use PowerShell.

```powershell
$env:PYTHONPATH = "apps/api"
$env:JARVIS_AGENT_PROJECTS = (Resolve-Path .\examples\Studio).Path
$env:JARVIS_AGENT_OUTPUTS = Join-Path $HOME "JarvisReports"
New-Item -ItemType Directory -Force -Path $env:JARVIS_AGENT_OUTPUTS | Out-Null
.\.venv\Scripts\python.exe -m jarvis.desktop
```

The PC API and worker must have the same configuration. To persist these choices use the local ignored `.env` file with literal absolute paths. Use a colon on Linux or a semicolon on Windows to separate multiple choices. Leave both variables empty to disable project access. Do not authorize a whole home directory, a network share, a cloud-synced output, a secrets directory or an untrusted writable parent. Use dedicated, non-overlapping directories on a local filesystem. Folder names and output choices are visible to the signed-in owner.

1. Sign in. Choose offline mode during setup if desired. Open **Missions → Project agent**.
2. Select **Project review** or type “Inspect this authorized demo project, identify its problems, and produce a prioritized Markdown report.” For a literal search try `Find "rounding"`. Quoted text is limited to 60 characters. The desktop sample has no injected JSON error.
3. Pick both folders. Optionally include up to six Cortex records and twelve tasks. Inspect the exact selections in **Review permissions**. The report can include local excerpts and filenames. It is a **plaintext file** outside the vault. A report and its encrypted mission history are point-in-time copies. Deleting an original record does not erase these copies.
4. Approve the displayed scope within five minutes. The worker has fifteen minutes from approval, including pauses. View criteria and effort by expanding any step. You can change screens, use Chat and reopen the job from mission history. Pause stops further commits. Cancel and Stop Jobs invalidate current work. Stop Jobs also revokes outstanding project grants. None of these undo a file already written or recall an in-flight provider request.
5. Open **File and verification receipt** for the path and SHA-256. The preview is the verified delivery snapshot. Later changes on disk are outside the receipt. Inspect citations before acting. For expired permissions, changed selections, a lost model request or a second project change, start a fresh review.

[Composer](../design/screenshots/agent-compose.png) · [Permissions](../design/screenshots/agent-approval.png) · [Report](../design/screenshots/agent-report.png) · [Narrow layout](../design/screenshots/agent-mobile.png)

[Linux execution](../design/screenshots/agent-linux-running.png) · [Linux delivery](../design/screenshots/agent-linux-report.png)

## Supported work and limits

- This release supports English static project reviews, document checks and a quoted literal search. Local planning uses deterministic rules. A successful verification covers the approved checks and exact output. It cannot establish overall software quality or satisfy arbitrary goals.
- Inspection checks for README and conventional test paths. Documentation extracts headings and checks simple relative Markdown references against the readable inventory. Search detects invalid JSON, possible conflict markers and TODO, FIXME or BUG annotations. P1 covers parse errors and conflict markers, P2 covers missing basics and unresolved references, P3 covers TODOs. Results include at most 30 search findings, 15 document findings and 10 literal hits. No code, builds or tests inside the selected folder run.
- Only eligible UTF-8 text, Markdown, reStructuredText, JSON, TOML, Python, JS/TS including JSX/TSX, CSS, Go and Rust files are inspected. The scanner restricts names, skips hidden paths, common build trees, binary content and recognized credential patterns. It refuses unsafe links. Limits are 2,000 directory entries, eight nested levels, 160 readable files, 128 KiB per file and 2 MiB total. Secret detection is incomplete. Review only material you can safely copy to the report.
- No shell, device control, webpage requests, messaging, deletion, overwrites, payments, GitHub, Gmail or calendar actions exist in this registry. New consequential actions need their own exact approvals. Files and returned model data never confer permission.
- Local projects remain on the PC. For optional Gemini planning, use [private integration setup](NEURAL_ATLAS.md#private-setup) only if you intend to authorize a provider request. A successful connection test does not establish a free tier. Keep billing disabled, verify your own limits, and use a synthetic objective. On review, check the exact objective and planning instruction. The structured schema lists allowed read tools. Selecting evidence discloses the corresponding tool names, never the selected IDs, values, files, folders or report. Anything typed into the objective is sent with it.
- A single approved planning call reserves the existing quota. Malformed responses, offline credentials, unavailable models or exhausted limits block execution. There is no automatic switch or paid fallback. Provider behavior was tested with mocks. An owner-authorized live test remains outstanding.
