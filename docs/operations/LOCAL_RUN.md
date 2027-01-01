# Local prototype

Prerequisites are Python 3.12–3.14, uv, Node 24 and npm. Docker is optional.

## Run

1. Run `make setup`.
2. Copy `.env.example` to `.env` and set a long unique `JARVIS_PASSWORD` locally. Keep the file private.
3. Run `make api`, `make worker` and `make web` in separate terminals from the repository root.
4. Open the Vite URL printed by `make web`. Sign in with the configured password.

Alternatively, run `cd apps/web && npm run build` followed by `make api` and `make worker` to serve the built dashboard at http://127.0.0.1:8000. With Docker, set the same local .env password and run `docker compose up --build`, then open that address. Stop with `docker compose down`. The named volume retains the database.

The prototype is intended for loopback use. Do not expose it publicly. Set secure cookies and configure HTTPS at a trusted ingress before any remote use. No credentials are provided by default.

## Demo

Create a reminder a minute in the future. Stop and restart the worker before it is due. Activity records a single local mock delivery. Cancel a second reminder before it is due. Use Stop jobs to pause processing and Resume jobs to continue. Chat accepts `/remind {"title":"Check applications","due":"2030-01-01T09:00:00Z"}`. Memory supports create, edit, delete and API export at `/api/v1/memory/export`.

The mock provider is deterministic. Deliveries are SQLite records, with no Telegram messages. Device pairing, external approvals, voice, real AI and missions are not available. The local skill registry only permits task creation. Recurrence uses fixed seconds, so daylight saving changes may shift wall-clock time. Ambiguous local times require an explicit offset through the API.

## Checks

Run `make lint`, `make test`, and `cd apps/web && npm run build`. CI runs these checks on Python 3.12 and Node 24.

For browser smoke testing install Playwright separately and run `node scripts/browser-smoke.mjs` against a running test instance with `JARVIS_URL` and `JARVIS_TEST_PASSWORD` set. Set `CHROMIUM_PATH` for a system Chromium and `PLAYWRIGHT_MODULE` if Playwright is installed outside the repository. Use an isolated database and a synthetic password. The smoke test creates and cancels a task and creates and deletes a memory.
