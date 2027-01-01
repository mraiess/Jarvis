# Local prototype

Prerequisites are Python 3.12–3.14, uv, Node 24 and npm. Docker is optional.

## Desktop

Follow [desktop setup for Linux or Windows](../../README.md#desktop-and-browser). The desktop host runs separately from FastAPI. Keep a foreground server terminal open while delivery is required. The checkout desktop launcher can also supervise a detached service. Desktop compilation is unnecessary for browser-only use.

## Run

For first use, run `make setup`, `make init`, then `make run` from the repository root. Open http://127.0.0.1:18743. Ctrl+C stops the API and worker. For subsequent offline starts with an existing build, use `make start`. If necessary, change the port with `JARVIS_PORT=18744 make run`.

`make init` creates a private `.env` containing a salted Argon2 hash. It refuses to overwrite an existing file. A legacy `JARVIS_PASSWORD` works if no hash is set. The API uses one process. Restarting it signs out all sessions. Keep .env, SQLite files, memory exports and any backups private. Private text is encrypted. See [Cortex key storage](CORTEX.md#protect-an-existing-installation).

For development, run `make api`, `make worker` and `make web` in separate terminals from the repository root. Open the Vite URL. Use the same JARVIS_PORT in each shell.

For the verified Docker alternative, initialize the password and use `docker compose up --build` and stop with `docker compose down`. Compose stores a separate database in its named volume.

The prototype is intended for loopback use. Do not expose it publicly. Set secure cookies and configure HTTPS at a trusted ingress before any remote use. No credentials are provided by default.

## Demo

In the command box, send `Remind me in 15 seconds to review my notes`. Stop and restart the worker before it is due. The Activity screen shows a single local mock delivery. Cancel another reminder before it is due. Stop jobs pauses delivery and cancels open approvals. Resume jobs reactivates pending reminders.

Other local examples include `List tasks`, `chno 3ndi lyoma?`, `Rappelle-moi demain à 09:00 de réviser` and `/remind {"title":"Check applications","due":"2030-01-01T09:00:00Z"}`. Commands use the workspace timezone unless you supply an explicit offset. A UTC clock in the footer indicates that browser and backend offset rules disagree. Enter times in UTC for that session. The Tasks screen handles fixed intervals. Daylight saving changes may shift wall-clock time. For ambiguous local times, supply an explicit offset through chat or the API.

Try `Remember Course: Physics`, `Retiens Cours: Physique` or `7fed Course: Physics` in the dashboard. Review the subject, value and optional expiry before saving. Discard or navigate away to clear the draft. `Recall Course` opens a local search of the latest 500 active memories. Recognized memory commands and search text stay out of the chat transcript. The activity log records only the request type and a random identifier. Ordinary chat messages are stored locally.

Use `System status` or `VPS mazal khdam?` to see local worker contact and paired device counts. Remote status remains unavailable.

Save, edit and export facts in Memory. Forget opens a deletion request in Approvals. Confirm within five minutes or deny to keep the entry. Entries with expiry dates are hidden at expiry and removed by worker maintenance. Local JSON exports remain your responsibility.

The default startup uses only local commands and SQLite mock delivery. The [Gemini probe](../ai/API_ACCESS.md) and [Telegram poller](../integrations/TELEGRAM_VOICE.md) are separate opt-in programs with offline tests only. [Three English voice queries](../integrations/TELEGRAM_VOICE.md#j-014-optional-english-voice-queries) have a separate offline test with generated speech. The [read-only Linux client](../../WHAT_YOU_SHOULD_DO.md#4-optional-linux-device-check) runs separately on the same computer. Calls, cloud chat, remote PC control and multi-step missions remain unavailable.

To rehearse native local recovery, see [encrypted backup and restore](DEPLOYMENT.md#j-022-manual-recovery-for-the-native-local-app).

## Checks

Run `make lint`, `make test`, then `make browser`. The latter builds the dashboard, starts an isolated API on an ephemeral loopback port and restarts a test worker against temporary data. It uses system Chromium at `/usr/bin/chromium` or `CHROMIUM_PATH`. Otherwise install the locked Playwright browser with `(cd apps/web && npx playwright install chromium)`. Set `JARVIS_SCREENSHOTS` to an absolute directory to retain screenshots of the synthetic demo. CI is configured for Python 3.12 and Node 24.

`make test` includes the optional Gemini SDK tests with network calls blocked in their fixtures. The SDK may need to be downloaded on first run. For a local Docker check, run `make compose-check`. This builds a separate randomly named project with an isolated password, private ephemeral port and temporary database. It verifies an actual worker restart, then removes only its test resources.
