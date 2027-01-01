# Local prototype

Prerequisites are Python 3.12–3.14, uv, Node 24 and npm. Docker is optional.

## Run

For first use, run `make setup`, `make init`, then `make run` from the repository root. Open http://127.0.0.1:18743. Ctrl+C stops the API and worker. For subsequent offline starts with an existing build, use `make start`. If necessary, change the port with `JARVIS_PORT=18744 make run`.

`make init` creates a private `.env` containing a salted Argon2 hash. It refuses to overwrite an existing file. A legacy `JARVIS_PASSWORD` works if no hash is set. The API uses one process. Restarting it signs out all sessions. Keep .env, SQLite files, memory exports and any backups private. SQLite contents are local plaintext.

For development, run `make api`, `make worker` and `make web` in separate terminals from the repository root. Open the Vite URL. Use the same JARVIS_PORT in each shell.

Optional Docker path under review — after initializing the password, use `docker compose up --build` and stop with `docker compose down`. Compose stores a separate database in its named volume.

The prototype is intended for loopback use. Do not expose it publicly. Set secure cookies and configure HTTPS at a trusted ingress before any remote use. No credentials are provided by default.

## Demo

Create a reminder a minute in the future. Stop and restart the worker before it is due. Activity records a single local mock delivery. Cancel a second reminder before it is due. Use Stop jobs to pause processing and Resume jobs to continue. Chat accepts `/remind {"title":"Check applications","due":"2030-01-01T09:00:00Z"}`. Memory supports create, edit, delete and API export at `/api/v1/memory/export`.

The mock provider is deterministic. Deliveries are SQLite records, with no Telegram messages. Device pairing, external approvals, voice, real AI and missions are not available. The local skill registry only permits task creation. Recurrence uses fixed seconds, so daylight saving changes may shift wall-clock time. Ambiguous local times require an explicit offset through the API.

## Checks

Run `make lint`, `make test`, and `cd apps/web && npm run build`. CI runs these checks on Python 3.12 and Node 24.

For browser smoke testing install Playwright separately and run `node scripts/browser-smoke.mjs` against a running test instance with `JARVIS_URL` and `JARVIS_TEST_PASSWORD` set. Set `CHROMIUM_PATH` for a system Chromium and `PLAYWRIGHT_MODULE` if Playwright is installed outside the repository. Use an isolated database and a synthetic password. The smoke test creates and cancels a task and creates and deletes a memory.
