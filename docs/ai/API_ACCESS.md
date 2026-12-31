# Gemini API access — verified dashboard and smoke-test gate

**Observed 2026-12-31:** owner’s primary Google account had an existing project named My First Project, two existing Gemini API keys marked Free tier, and visible non-zero model limits in AI Studio Rate Limit. This is a read-only dashboard verification. No API key was revealed, created, copied or tested; no billing was enabled.

| Model in account dashboard | Requests/min | Tokens/min | Requests/day |
|---|---:|---:|---:|
| Gemini 3.5 Flash Lite | 15 | 250,000 | 500 |
| Gemini 3.8 Flash | 5 | 250,000 | 20 |
| Gemini Live 1 | 5 | 65,000 | 20 |
| Gemini Live Duplex 1 | 5 | 65,000 | 5 |

Limits observed in the same existing-key project. They may change; re-check the current dashboard and official model list before implementation. Live API request counts are not a promise of minutes or session length. The consumer Google AI plan does not mean unlimited developer API. The two keys in the same project do not multiply the project's quota.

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
