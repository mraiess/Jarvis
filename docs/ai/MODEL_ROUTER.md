# AI and model routing

See [current model gates](../operations/LIVE_INTELLIGENCE.md) for the one-use text preview, single planning grant and optional bounded voice channel. Earlier routing plans below are historical.

## V1 provider choice (agreed)
Gemini primary. Candidate IDs verified in Google pricing docs at planning time (2026-12-31): `gemini-3.8-flash` for complex reasoning and tool planning, `gemini-3.5-flash-lite` for the routine/default model, and `gemini-live-1` or a verified eligible live model for calls. Discover available models and quotas in owner's AI Studio project; these IDs and availability may change. The owner’s primary AI Studio dashboard was verified on 2026-12-31: existing Free tier project and two existing API keys; actual text inference and Live calls are still untested. See [API_ACCESS.md](API_ACCESS.md) for observed quotas and the smoke-test gate. Google AI subscription is not an unlimited API billing plan.

Source: [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [billing](https://ai.google.dev/gemini-api/docs/billing), [Live API](https://ai.google.dev/gemini-api/docs/live).

## Router rules
| request | preferred | fallback |
|---|---|---|
| small classification/summarization | Flash-Lite | Flash, configured local |
| multi-step plan/tool schema | Flash | approved alternative or ask owner |
| live conversation | Gemini Live | voice notes/text, optionally local speech chain |
| private content | local or deterministic | redact / ask before cloud |
| provider quota hit | bounded queue | local if online, otherwise notify |
| scheduled deterministic reminder | no model | no model |

Future local candidate: [Qwen3 8B via Ollama](https://ollama.com/library/qwen3), quantized ~5.2 GB weights; 8 GB GPU total means limited context and concurrent workloads. Benchmark, do not guarantee. Add smaller model if latency/VRAM requires. PC may be off, so not mandatory for V1.

## Adapter contract
- Input: conversation ID, messages, allowed tool schemas, context budget, locale, request ID, response schema, cancellation signal.
- Output: text or typed intent/tool requests, token usage if reported, finish reason, provider/model, latency and errors.
- Live: session start/end, streaming audio input/output and optional transcript/tool events. Stop playback on interruption; no persistent session when idle.
- Parse/validate structured output before action; reject unknown fields, invalid IDs, unknown tools, unsafe paths. Never treat provider assertions as action results.
- Deterministic mock: predictable chat, intents, tool calls, quota/network failure fixtures.

## Cost controls and privacy
Keep the existing Free tier project and paid billing disabled; use Flash-Lite first (observed 500 requests/day vs 20 for Flash), reserve Flash for complex steps, and verify actual API access before enabling live integration. Explicit configuration `ALLOW_PAID_MODELS=false` and per-day/token/session-duration caps. Never auto-upgrade or alternate API projects to evade a quota. Track quota locally and use exponential backoff for 429; cap retries. Refuse paid-only tools unless owner separately approves and defines budget. No credentials or raw memory in prompts, avoid sending sensitive documents. Current free-tier Gemini data can be used for product improvement; display a clear cloud indicator and let owner opt out of cloud processing per request. Do not log raw prompts by default.

## Evaluation
Create representative mixed Darija, French, English prompts for reminders, ambiguous times, risk, tool failures, memory and coding. Measure exact structured-intent match, tool schema validity, refusal of unauthorized actions, latency, quota use and voice interruption. Compare actual models before claiming quality. Version prompts/config; regression tests mock provider. Model updates must not change policy.

## Local limits for the diagnostic

J-011 is partially implemented. Normal chat runs on local rules. The only cloud entry point is the separate [J-010 probe](API_ACCESS.md#j-010-local-probe). The [local ledger](../../apps/api/jarvis/quota.py) reserves attempts in SQLite before dispatch. It uses the [documented Gemini daily reset](https://ai.google.dev/gemini-api/docs/rate-limits) at midnight Pacific time and a rolling 60-second window. Limits apply to this installation and model across keys. The ledger cannot see other clients or actual provider quotas.

| Optional setting | Default | Allowed values |
| --- | ---: | --- |
| GEMINI_PROBE_RPM | 1 | 1–5 |
| GEMINI_PROBE_RPD | 5 | 1–25 |
| GEMINI_PROBE_TPM | 512 | 1–2048 |

These are conservative local diagnostic settings. Each attempt reserves 256 tokens, or the reported total if greater once known. A lower budget blocks the request. Timeouts and interruptions count. Consecutive quota errors impose a 1–32 minute exponential cooldown. The CLI never retries by itself. Settings shows local attempts and reported usage only. Neither a normal chat request nor a quota error can trigger a paid fallback. Live project verification and the full model router remain open.
