# Roadmap and delivery milestones

Status legend: [ ] planned, [~] in progress, [x] verified complete. Local prototype verified with mock delivery. Deployment remains untested.

## M0 — Specification and project hygiene
- [x] Publish complete Markdown specification; decisions documented for implementation review.
- [x] Local demo scope confirmed. Live credentials and authorization remain separate gates.
- [x] Repository structure, ignore rules, environment template and CI configuration.
The owner authorized local implementation.

## M1 — Core vertical slice (local)
- [x] Single-owner API auth, SQLite migrations, mock provider.
- [x] Conversation, task/reminder, memory CRUD, structured intent validation.
- [x] Persistent scheduler, action policy/audit, event stream.
- [x] React dashboard, task state, approvals, edit/delete memory.
Gate: deterministic reminder survives restart, confirms actual result and respects deny/cancel; tests pass.

## M2 — Gemini and Telegram
- [ ] Verify Google AI Studio free-tier eligibility without paid billing, configure secret securely.
- [~] Implement configurable Gemini router, quota/timeout/failure handling, redact context.
- [~] Register owner-authorized bot, chat + voice notes, task notifications and callback approvals.
- [ ] Run demo with real owner account after authorization; no external sends.
Gate: chat in Darija/FR/EN, real reminder delivered once, quota exhaustion safely handled.

## M3 — Native calls
- [ ] Separate Telegram user account and PyTgCalls/NTgCalls compatibility spike.
- [ ] Inbound/outbound owner-only with verified bidirectional audio.
- [ ] Gemini Live session bridge, interruption/hangup and quiet hours.
Gate: actual two-way test on target account/clients and resource/latency report. If blocked, maintain bot voice and in-app live call fallback.

## M4 — Secure device and skills
- [x] Local Linux pairing and read-only health, including online and offline status. Cross-host checks remain open.
- [ ] Approved low-risk actions, strict schemas and scoped paths.
- [ ] GitHub read, Gmail/calendar read scopes then separate approval for writes.
Gate: PC offline does not prevent server tasks; action trace correct; policy and replay tests pass.

## M5 — Mission mode and operations
- [ ] Multi-step planner, persistent mission/step lifecycle, meaningful proactive reports.
- [ ] UI polish, agent role extensions as warranted.
- [~] Manual encrypted local recovery tested. Docker deployment on existing VPS, backup automation, resource measurement and hosted rollback pending.
Gate: end-to-end demo on actual deployment, security/resource tests, owner review. Avoid paid resources.

## M6 — Optional expansion
- [ ] Local Ollama model and local voice processing.
- [ ] Wake word, richer browser and desktop skills, mobile/PWA enhancements.
- [ ] Custom plugin SDK, scoped specialist agents, memory retrieval quality improvements.
No release dates promised before technical spikes.
