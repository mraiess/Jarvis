# Skills, autonomy, and desktop agent

## Skills
Manifest schema: stable ID, version, description, input/output JSON schema, permission scope, risk class, supported platforms, dependencies, timeout, retry policy, idempotency behavior, secrets reference, capabilities (read/write/network), health status. App registers reviewed skills; tool discovery exposes only permitted subset to model. Version manifests alongside contracts.

Initial skills:
- task.create/list/update/cancel, memory.get/propose/delete, time.now;
- system.status (read-only), device.status, telegram.notify_owner;
- github.read_repo/read_prs, calendar.read_events, gmail.search/read (optional, scoped).
Later: desktop.open_app, desktop.list_files in explicit workspace, approved copy/move; browser.read_public_page, extract source links; external posting/writing only after exact approval; coding worker operates in isolated repository, tests and proposed patch, no silent push.

## Mission planner
A goal becomes mission, plan, ordered dependencies, steps, deadlines, limits and expected output. A step can be deterministic or model-assisted and must reference a typed skill. States: draft/planned/running/waiting_approval/waiting_resource/paused/succeeded/failed/cancelled. Distinguish partial from full success. Agent proposes revised plan when blocked, preserving authorized boundaries.

A future team uses researcher, developer and reviewer roles with separate scopes. They receive minimum context and submit structured findings (source/time/evidence, limitations). Reviewer validates patch/test or findings before action; only orchestrator can authorize external effects. Never treat agents as new authorities.

## Persistent scheduler
Jobs include ID, parent mission, UTC due time, original timezone, recurrence, next run, lease token and expiry, attempts, status, cancellation flag, idempotency key per occurrence. SQLite conditional lease/update in transaction prevents concurrent claim; worker heartbeats, stale leases recovered. DST policy explicit (ask about ambiguous user times; use IANA timezone). Bounded retries with exponential backoff for transient failure, failure state for permanent issues. Avoid always-running model loop: periodic sleep and deterministic scheduling.

Notifications deduplicate by job occurrence and content. Quiet hours (Africa/Casablanca default, user editable). Alert only for meaningful change. Pause all/individual jobs. Jobs requiring PC remain waiting_resource with expiry or user-approved recheck, not uncontrolled replay. Uncertain effect recheck instead of duplicate send.

## PC worker
Opt-in installation on Linux/Windows. Pair with server using short-lived token and device label; owner confirms fingerprint. Transport outbound TLS or private tunnel; no public command port. Heartbeat includes status, capabilities, timestamp and health. Tools act only under current policy + local allowlist; refuse unknown paths/commands, privilege escalations, sensitive data and tampering.
- P0: heartbeat/metrics mock, online/offline UI.
- P1: real read-only status, open approved applications and selected non-sensitive files.
- P2: browser/desktop integrations with owner visible control, cancellation and approval, optional wake word activated locally.
PC off: cannot run apps or models. Server remains available and clearly indicates unavailable local resources.

## Example mission
“Find potential QR-menu clients tomorrow.” Plan limited public lookup, shortlist verified businesses with source and why fit, draft messages; owner reviews before any send. Stop when deadline/target met. This validates task execution, sources, audit and permission boundaries without unsolicited outreach.

## J-017 local Linux pairing

The [foreground client](../../apps/api/jarvis/device_client.py) connects only to 127.0.0.1 on the dashboard port. It reports a timestamp, Linux platform, logical CPU count and one-minute load average. It cannot receive commands, open applications or read personal files. It starts only when you run it. The API stores only the latest sample. This prototype has been tested on one computer. No network tunnel or remote listener is set up.

- The signed-in owner issues a private code for a named device. The server saves its digest and lets one client claim it within five minutes. The client generates an Ed25519 key using [cryptography](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/) and proves key possession. Compare the complete fingerprint on both screens before approving. The same five-minute deadline covers both steps.
- The client keeps its private identity in the ignored file `.jarvis-device.key` (mode 0600). Keep the file private. The API receives only the public key. Use `make device-fingerprint` to recheck the fingerprint. A lost client identity requires revoking the device and pairing again.
- Health samples carry a signature, the device ID and a timestamp. The server rejects timestamp reuse, changes, samples more than 30 seconds away from server time and unpaired or revoked devices. Keep both clocks in sync. Heartbeats run every 10 seconds and expire after 35 seconds. A stale device loses its displayed metrics.
- Stop jobs cancels unfinished pairing and blocks reports. An existing pairing remains registered. If the client exits, restart with `make device` after resuming jobs. Revocation removes the server registration and stops subsequent reports. To uninstall, stop the foreground process, revoke it in Devices, then remove only the corresponding local identity file. Never reuse or send that file to someone else.
