# Gemini API access — verified dashboard and smoke-test gate

The current [owner validation guide](../operations/LIVE_INTELLIGENCE.md#owner-only-gemini-validation) distinguishes the response receipt from billing and quota checks. Historical observations below do not establish present eligibility.

**Observed 2026-12-31:** owner’s primary Google account had an existing project named My First Project, two existing Gemini API keys marked Free tier, and visible non-zero model limits in AI Studio Rate Limit. This is a read-only dashboard verification. No API key was revealed, created, copied or tested; no billing was enabled.

| Model in account dashboard | Requests/min | Tokens/min | Requests/day |
|---|---:|---:|---:|
| Gemini 3.5 Flash Lite | 15 | 250,000 | 500 |
| Gemini 3.8 Flash | 5 | 250,000 | 20 |
| Gemini Live 1 | 5 | 65,000 | 20 |
| Gemini Live Duplex 1 | 5 | 65,000 | 5 |

Limits observed in the same existing-key project. They may change; re-check the current dashboard and official model list before implementation. Live API request counts are not a promise of minutes or session length. The consumer Google AI plan does not mean unlimited developer API. The two keys in the same project do not multiply the project's quota.

## Desktop enrollment

Use [the owner wizard](../operations/NEURAL_ATLAS.md#private-setup) for this development branch. The model list and capabilities are determined by the reviewed backend adapter. The historical dashboard figures above do not determine live quota. The following CLI procedure is an alternative for existing server configurations. Do not duplicate a wizard credential in environment files.

## Decision
Use Flash-Lite as routine/default model because it has far more daily calls. Reserve Flash for difficult reasoning. Use Gemini Live 1 for call experiments; Duplex optional once tested. Optimize context and scheduler so deterministic tasks do not waste API quota. Do not use fresh keys/projects to bypass limits. Keep billing disabled and no paid-only providers selected.

## Actual API verification (required before claiming integration)
1. Owner opens [AI Studio API keys](https://aistudio.google.com/api-keys) with intended account, confirms key belongs to free-tier project. Avoid displaying key on shared screen. Owner stores existing key in ignored local .env or OS secret store; never paste it into README, issues, logs, chat or code. Do not create more keys unnecessarily.
2. Confirm the official model ID and [rate limits](https://aistudio.google.com/rate-limit) for that exact project; inspect [pricing](https://ai.google.dev/gemini-api/docs/pricing)/[billing](https://ai.google.dev/gemini-api/docs/billing).
3. On authorized local environment, use the official Google GenAI SDK and a minimal script reading `GEMINI_API_KEY` from environment. Send one harmless synthetic prompt such as “Reply only with JARVIS_OK”, using configured Flash-Lite ID; check response/HTTP status. Never print key. Do not include personal data or execute any tools.
4. Record only model ID, project tier, date, status, returned synthetic answer, observed latency and failure class in docs/planning/PROGRESS.md. If 401/403/429 use clear error and resolve access/limits; no paid upgrade. Successful dashboard access alone is not successful inference.
5. Separately verify configured Live model using brief owner-approved audio session; measure two-way media/interruptions; shut down immediately. This is distinct from proving Telegram P2P calls.
6. Router must keep working in mock mode without provider key and safely handle quota/timeout. Set conservative configurable request caps below live limits; no account or billing changes automatically.

Current status: dashboard eligibility verified, actual text request NOT tested, Live request NOT tested, no native call test. All need implementation evidence.

## J-010 local probe

The [probe](../../apps/api/jarvis/gemini_probe.py) is separate from the API and worker. Reviewed the [Google Python SDK](https://github.com/googleapis/python-genai), [pricing](https://ai.google.dev/gemini-api/docs/pricing), [billing](https://ai.google.dev/gemini-api/docs/billing) and [error handling](https://ai.google.dev/gemini-api/docs/troubleshooting). This probe accepts only `gemini-3.5-flash-lite`. It disables automatic retries and redirects. Local tests exercise the SDK against a synthetic transport with network access blocked.

1. Keep the prototype offline with `make test-gemini` to run synthetic tests. No provider key is needed.
2. For an optional live check, first confirm the current model ID, project, quota and free status in AI Studio. If uncertain, stop here. The CLI cannot inspect your billing settings.
3. For local setup, `make configure-gemini` prompts privately and creates the ignored configuration without sending a request. It refuses to overwrite existing settings. Alternatively, use an OS secret store or a private, ignored `.env.gemini` file (mode 0600) containing `GEMINI_API_KEY`, `GEMINI_MODEL` and `ALLOW_PAID_MODELS=false`. Avoid entering the key directly in shell commands. Keep these separate from the dashboard's `.env`. Existing environment variables take precedence.
4. From the repository root, run `PYTHONPATH=apps/api uv run --frozen --extra gemini python -m jarvis.gemini_probe` to check configuration without invoking the model. The optional SDK may need to be downloaded.
5. Only after the owner explicitly authorizes one request and checks free access, add `--confirm-free-tier --send-once` to that command. This sends only the fixed synthetic prompt. A verified result requires HTTP 200 and exactly `JARVIS_OK` after trimming whitespace.

No test enables cloud chat or sends local tasks, memory or transcripts.

The diagnostic reserves a local request before dispatch, honors Stop jobs and applies [per-minute, daily and token limits](MODEL_ROUTER.md#local-limits-for-the-diagnostic). Use the same checkout and SQLite path as the dashboard to see the counters in Settings. Keep any API key in the dedicated private file or process environment. Only model ID, timestamps, status, token counts and latency go into the usage ledger.
