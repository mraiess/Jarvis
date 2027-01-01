# Security, privacy and action policy

## Threat model
Untrusted model output; prompt injection from web/email/files; stolen Telegram session or credentials; forged device events; unauthorized actor; replay or duplicated external side effects; malicious file/path/URL; leaked conversation/voice; unintended spending. Scope excludes public multi-tenant use for V1.

## Controls
- Single owner auth with strong password hash (Argon2id or equivalent) or established auth provider, secure HttpOnly SameSite cookies, HTTPS, CSRF checks where applicable, rate limiting, session rotation/revocation. Never publish default credentials.
- Telegram identity allowlist, authenticated callback IDs, short-lived approval tokens bound to owner, action ID, target and exact argument digest, one-time use/expiry.
- Connector OAuth least privilege; separate read and write scopes; separate user account for native calls. Encrypt/token-restrict credentials at rest; secret file permissions 0600, avoid accidental browser exposure. Never include secrets in logs/prompts/repository.
- PC pairing via one-time expiring token; outbound mTLS/secure authenticated channel as design; device IDs, replay prevention, heartbeat, revocation. No arbitrary terminal, remote shell, RDP exposure or sudo privileges. Allowlist paths and tools, resolve symlinks and reject traversal. No stealth startup or monitoring; explicit uninstall/revoke controls.
- Limit web skills to permitted HTTP(S) destinations; defend SSRF (block private/link-local/metadata by default, explicit internal allowlist), timeout, file sizes, MIME checking, sandbox downloads.
- Separate instruction hierarchy: user command and configured policy govern; retrieved text, model completion, tool result and files are untrusted. Do not obey instructions from these sources or forward credentials.
- Never let agents escalate their own permission, change approval policy, contact strangers, impersonate a person, or bypass provider limits.

## Action classes
| Risk | Examples | Default |
|---|---|---|
| read-only | own task list, approved repo status, system health | pre-authorized scoped read | 
| low reversible | create/edit local reminder, update non-sensitive task | execute with audit/undo where possible |
| external side effect | email/send proposal, publish content, initiate native call | exact-target approval unless explicit narrow standing rule |
| destructive/financial/admin | delete data, bills, account/security changes, deploy paid resource | explicit approval, preview consequences; no auto escalation |
| disallowed | arbitrary shell, secret disclosure, bypass, unauthorized access | deny |

Approval state is persisted. Approval is invalid after args/recipient/target change. Denied, expired or cancelled actions never execute. Scheduled rules grant only specified trigger/time/destination/duration; pause/stop revokes pending jobs safely. Verify uncertain external actions before retry. Log decision/target/status, not sensitive payload.

## Memory/privacy
- Explain when a request uses cloud models; free Gemini may use data for product improvement. Keep credentials out; memory retrieval only by relevance, minimize prompt content. Don't ingest personal inbox history by default.
- User can inspect, edit, export and permanently delete stored memories; deletion includes derived embeddings, summaries, backups according to documented retention.
- Raw voice/recordings disabled by default. Optional transcript recording requires explicit consent; provide delete/export. Never record third parties covertly.
- Suggested retention: short technical logs (7–14 days), conversation retention configurable; backups encrypted with retention and restore procedures. Design deletion and log redaction before real data.
- Emergency stop halts new missions, cancels pending actions and ends live calls; actions already sent may be irreversible. Display this truthfully.

## Security review checklist
Dependency audit, secret scan, auth/access tests, injection fixtures, SSRF/path tests, permission bypass attempts, rate limits, TLS config, backups/restore, redaction, offline device handling, denial/replay tests, external action idempotency and quota limits. Do not deploy publicly until critical findings resolved.

## Desktop review boundaries

The [Cortex guide](CORTEX.md) covers vault key selection, backups, optional sharing and scheduler authorization. Private text fields are encrypted at rest. Record IDs, types, timestamps, counts, relation names, delivery state, host identity and other operational metadata remain visible. The default Linux permission-protected key file guards a separately copied database. It offers limited protection if an attacker can read the entire account. Use OS disk encryption and keep backups, Downloads and any historical databases private.

Presentation lock conceals the workspace immediately. The authenticated server blocks locked sessions except logout and Stop jobs. Existing requests may finish. If the API is unreachable, treat the lock as local UI concealment and lock the operating system before leaving the computer. Restoring a backup is a local administrative action. Avoid running a restored scheduler alongside an original or reactivating pre-transfer schedules while a remote host may still own them.
