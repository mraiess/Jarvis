# Testing and release criteria

These are target checks. See [observed results](../planning/PROGRESS.md) for tested scope. Report observed test results only. CI should use mock providers and synthetic data; no secrets and no live external sends.

## Unit
- Parsing and validation timezone/Darija dates, recurrence, intent schema, malformed and unexpected tool fields.
- Policy matrix per action type; unknown skill, revoked scope, changed/expired/replayed approval, non-owner identity.
- Memory edit/delete, retention, redaction, minimal scoped context and source tracking.
- Router behavior: mock outputs, timeouts, 429, invalid schema, fallback after quota, no paid model, cancellation.
- Scheduler lease, atomic claim, idempotent occurrence, retries, cancellation, offline device state.
- Connector events duplicate/invalid webhook/Telegram updates, escaped text.
- PC agent allowlist, invalid path/symlink/traversal, invalid token/path, stale/replayed event; no arbitrary shell.

## Integration
Use temp SQLite DB with migrations, actual API auth, scoped requests, event stream, jobs, approvals. Restart worker during claim and after side effect with mocked delivery to prove duplicate protection; test ambiguous external outcome and manual recovery. Verify backups and restore, deletion of memories/derived references. Simulate provider downtime and PC offline. Validate readiness on degraded connector.

## Browser E2E
Login → dashboard → ask text → create reminder → view job → simulate worker run → see verified notification; cancellation/quiet hours; memory edit/delete; approval deny then no action; device disconnect; stop; mobile and keyboard navigation. Show actual status and no fake test messages. Accessibility contrast, labels and reduced motion.

## Native Telegram calls experimental test
See docs/integrations/TELEGRAM_VOICE.md prerequisites. Actual distinct owner-approved account and two native calls (one in each direction); verify media both ways, owner-only, reject unauthorized with no recording, barge-in and hangup, timeout, offline/429 fallback. Capture latency/RAM/CPU and exact client/version/device tested; never mark calls done merely from connection success. Manual real-world test only after approval; mock CI uses fabricated call identifiers.

## Security and resource acceptance
- Secret scan: repository and logs contain no sensitive values.
- Auth/CSRF/access tests, injection fixtures, SSRF and path allowlist, cross-owner simulation, rate limits, action audit.
- Backup restore runbook verified with synthetic fixtures before sensitive data.
- Test 30-minute single-user workload on 2 GiB-equivalent host with one active job/call, measure peak memory, disk and CPU. No OOM/unbounded queue; tune or disable heavy features.
- Free-plan controls: quota exhausted does not trigger charges/automatic provider paid fallback.
- Verify installation from clean checkout, lint/typecheck, automated tests, real entry point. Record exact environment/commands/results in release note; distinguish mock and live results.

## Release gates
V1: local deterministic flow, auth, persistent task/restart, user-editable memory, dashboard, bot tested with owner consent, no critical security findings. Native calls separate feature gate until P2P two-way audio success. Production deployment later only after backup, TLS, resource tests, spending protections and owner approval.
