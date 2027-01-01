# Live intelligence owner guide

The test profile used synthetic data, mocked provider transports and generated speech. **Live inference, personal account eligibility, physical audio and remote language quality are unverified.** Keep Gemini and microphone access disabled until you want to perform the corresponding checks.

## Offline launch

Use the repository root on `feat/jarvis-live-intelligence`. Install the [desktop prerequisites](../../README.md#desktop-and-browser). Before upgrading an existing vault, [back it up](CORTEX.md#protect-an-existing-installation). Schema 18 adds the latest connection test metadata. Stop a previous supervised service from Settings before changing its environment. Closing the desktop window may leave the service running.

On Linux, run `make setup` and then `make init` **only for a new profile**. Run `make agent-demo` for the isolated seven-step test without an owner password, microphone or key. To use the interface with fictional data, run the following.

```bash
export JARVIS_AGENT_PROJECTS="$PWD/examples/Studio"
export JARVIS_AGENT_OUTPUTS="$HOME/JarvisReports"
export JARVIS_AGENT_IMPORTS="$HOME/JarvisImports"
mkdir -p -m 700 "$JARVIS_AGENT_OUTPUTS" "$JARVIS_AGENT_IMPORTS"
make desktop-build
make desktop
```

For the browser, use `make run` in place of the last two commands and open [the local application](http://127.0.0.1:18743). Choose **Skip · Use offline**. Use the same variables with the API and worker. Set them in a private local environment for persistence. Avoid shared directories and cloud-synced folders. Reports are plaintext. Excerpts may also survive as encrypted mission snapshots after source edits.

On Windows, follow [the checkout setup](../../README.md#windows), then use PowerShell with a prepared release build.

```powershell
$env:PYTHONPATH = "apps/api"
$env:JARVIS_AGENT_PROJECTS = (Resolve-Path .\examples\Studio).Path
$env:JARVIS_AGENT_OUTPUTS = Join-Path $HOME "JarvisReports"
$env:JARVIS_AGENT_IMPORTS = Join-Path $HOME "JarvisImports"
New-Item -ItemType Directory -Force -Path $env:JARVIS_AGENT_OUTPUTS,$env:JARVIS_AGENT_IMPORTS | Out-Null
.\.venv\Scripts\python.exe -m jarvis.desktop
```

## Try a multilingual mission

Open **Missions → Project agent**. Check **Available tools and permissions** and select **Mission source**. Choose the report folder and review the objective, exact read scope, provider request if any, and output path before approval. Use Pause, Resume or Cancel as needed. Stop Jobs revokes outstanding project grants. A completed report includes a receipt with byte count and SHA-256. See [project limits](PROJECT_AGENT.md#supported-work-and-limits).

| Source | Example objective | What runs |
| --- | --- | --- |
| Authorized project | Vérifie les fichiers du projet et identifie les problèmes | Bounded local static checks |
| Authorized project | شوف المشروع و لخص المشاكل | Same checks with a Darija objective |
| Authorized project | Chouf had projet o 3tini rapport | Example Latin-script Darija pattern |
| Selected tasks and Cortex records | Liste les tâches choisies | Selected revisions only, sorted task dates in UTC |
| Calendar export | Résume le calendrier | Selected local snapshot, up to ten matching entries |
| Gmail export | Find "Budget" | Subject-header matches from the selected snapshot |
| Python documentation | Find "decode" | One approved HTTPS GET and cited paragraph excerpts |
| Public GitHub issues | List open issues | One approved GET for the first ten open items, excluding pull requests |

Local intent recognition covers selected patterns in three languages. It can reject unfamiliar phrasing and does not translate the report. Reports use English headings and preserve source text. Briefs extract highlights and list evidence. Unsupported objectives should be reformulated within the chosen scope.

### Local snapshots

Only the first configured imports folder is used. Available regular, single-link files up to 128 KiB appear as choices. Use a dedicated directory outside scanned projects and output folders. These examples use synthetic subsets of the [Calendar events list](https://developers.google.com/workspace/calendar/api/v3/reference/events/list) and [Gmail message metadata](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get) formats. No Google Workspace account is connected.

Save the following as `calendar.json` if desired.

```json
{"items":[{"summary":"Studio design review","start":{"date":"2027-01-11"}}]}
```

For `gmail.json`, use a JSON array of message metadata. Exclude bodies and attachments.

```json
[{"payload":{"headers":[{"name":"Subject","value":"Budget review"}]}}]
```

### Optional public reads

Set `JARVIS_OFFICIAL_PAGES=python-json,python-pathlib,python-sqlite` to offer fixed Python documentation pages. Set `JARVIS_PUBLIC_REPO` to one public repository in `owner/name` form to offer [GitHub issues](https://docs.github.com/en/rest/issues/issues#list-repository-issues). Restart the PC service. Leaving these variables empty disables the choices. The worker will contact only the approved destination. No query text, API keys, cookies, local records or files are included in these GETs. The destination sees normal network metadata. Redirects and oversized responses are refused. Verification checks the saved snapshot and citations without another GET. A failed or interrupted dispatch requires a fresh review. Both HTTP adapters have mock-only test evidence.

## Owner-only Gemini validation

The reviewed [text model](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) and [Live model](https://aistudio.google.com/docs/models/gemini-live-1) have separate capabilities and pricing. A model listing, a saved key or a successful response cannot establish the cost for your account. Older dashboard numbers in project history may have changed.

1. Check the exact key's project privately in [AI Studio](https://aistudio.google.com/api-keys). Check its [active limits](https://aistudio.google.com/rate-limit), current [pricing](https://ai.google.dev/gemini-api/docs/pricing) and [billing](https://ai.google.dev/gemini-api/docs/billing). Proceed only if the project is on the free tier, billing is disabled and the intended model has adequate free quota. Stop if uncertain. Keep `ALLOW_PAID_MODELS=false`.
2. On the owner PC only, open **Settings → Manage integrations**. Enter the key only in the masked field and save to the private vault. Never send it through chat, screenshots or shell commands. Saving does not contact Google.
3. To authorize a single synthetic test, check the displayed model and confirmation, then click **Test connection** once. The request asks for `JARVIS_OK`. Require HTTP 200, a single completed candidate and the expected response. Check latency and the displayed result. Invalid key, denied access, exhausted quota, unavailable model and transport failures block use. There is no automatic provider switch. Re-test after a key or model change or after 24 hours.
4. To run one separate planning check, finish setup with a sufficient local token budget, up to 2,048 tokens per minute. Allow a minute for the diagnostic reservation to clear. Use only the fictional Studio folder, an empty private output directory and **Project review**. Select Gemini. Leave tasks and memories unselected. Read the exact prompt and approve one request. The server includes a structured read-tool schema. File contents, directory names and records are excluded. Anything typed in the goal is sent.
5. Inspect the actual plan and verified tools, citations, file and receipt. One approved run gets one planning dispatch, a 15-minute grant and at most one local replan. Revoking the credential or switching offline blocks further execution of that cloud mission. Cancellation cannot unsend a request. Record only safe metadata, never the key. The existing Chat preview stays one-use.

## Voice and physical checks

On Linux, use `make run-voice` for the browser. For a prepared desktop build, run the following instead.

```bash
uv sync --frozen --extra voice --extra gemini
JARVIS_LOCAL_VOICE=1 make desktop
```

On Windows, run the same uv sync command, set `$env:JARVIS_LOCAL_VOICE = "1"` in the prepared PowerShell session and repeat the desktop launch. Offline recognition uses PocketSphinx. The normal click-to-query microphone and Alt+Space remain available.

**Only for a later physical test**, open **Voice session** from Chat or Cortex. Select the microphone, open a local session, and hold **Hold to talk** with the pointer or Space. Try “system status”, “list tasks” or “help me”. Release to finish. Check interim text, listening state and response. Local readback needs an installed English system voice and uses the default output. Press again to interrupt, mute playback, then stop. Check the OS microphone indicator disappears. Hiding the browser tab, locking, signing out or Stop Jobs must terminate the session. Test cancellation and device removal. No raw audio or transcript is persisted by JARVIS. Device names may be hidden until microphone permission is granted.

**Only with separate approval for live audio**, first verify free access and quota for `gemini-live-1` and complete text enrollment. Enable `JARVIS_GEMINI_LIVE=1` in the same voice-enabled service and restart. Select the exact channel and desired language and confirm the live authorization. This opens a new provider connection. Captured audio leaves the PC for Google processing. No tools, vault context or file access are attached. Provider data terms apply. Output-device selection requires browser support for AudioContext routing. The app refuses Live with unsupported proxy configurations. Keep required network restrictions in place.

The [Live SDK transport](https://aistudio.google.com/docs/live-api/get-started-sdk) uses manual turn boundaries, 16 kHz microphone PCM and 24 kHz returned PCM. One ticket expires unused after ten seconds. One connection permits three turns over at most 60 seconds, ten input seconds per turn and 15 seconds of returned audio total. The local ledger reserves 8,192 tokens per session and caps sessions at one per minute and two per Pacific day. These application limits are independent of account quotas. Never treat a reservation as a guarantee of provider usage. French and Darija remain unverified speech targets. Local offline speech recognizes only the English command grammar. Native phone calls remain separate.

[Generated-audio UI](../design/screenshots/voice-stream.png) · [Synthetic calendar brief](../design/screenshots/calendar-brief.png) · [Verification record](../planning/PROGRESS.md#live-intelligence)
