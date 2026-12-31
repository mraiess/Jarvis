# Data model, APIs and events

Design sketch; schema migrations and OpenAPI are generated only in implementation.

## Persistent entities
| Entity | Core fields |
|---|---|
| owner | id, locale, time_zone, preferences, auth metadata |
| conversation / message | id, owner_id, channel, role, content, timestamp, sensitivity, provider metadata |
| memory | id, owner_id, subject, value, type, source_id, relevance, confidence, sensitivity, created/updated, expiry |
| mission / step | id, goal, status, parent/dependencies, tool, typed args, expected result, progress, timestamps |
| job / occurrence | id, due_at_utc, user_timezone, recurrence, lease, attempt, status, dedup key, parent mission |
| action / approval | id, actor, exact target, sanitized args, args hash, risk, expiry, state, result evidence, error |
| connector | id, kind, scope, health, credential_reference, last_verified |
| device | id, label, key_reference, capabilities, state, last_heartbeat, revoked_at |
| call_session | id, direction, peer_id, state, started/ended, error, opt-in transcript reference |
| event / audit | id, correlation_id, timestamp, event type, object id, safe metadata |
| model_usage | provider/model, request id, input/output count, latency, estimated cost, timestamp |

SQLite with foreign keys and transactions; unique constraints on dedup keys and external update IDs; indexes on due time, actor, status, memory type, event sequence. Use UUID or ULID, UTC storage, timezone conversion at UI; no credentials in tables beyond encrypted references. Data migrations forward and backup tested. Real retention configurable and user export/delete.

## Proposed HTTP / WebSocket
- GET /health/live, GET /health/ready (minimal safe public response).
- POST /api/v1/auth/login, POST /logout, GET /me.
- GET/POST /conversations; GET/POST /conversations/{id}/messages; stream response events.
- GET/POST /missions; GET /missions/{id}; POST /missions/{id}/pause|resume|cancel.
- GET/POST /tasks; PATCH/DELETE /tasks/{id}; GET /jobs and /jobs/{id}/occurrences.
- GET/POST /memory; PATCH/DELETE /memory/{id}; export owner data.
- GET /actions; GET /approvals; POST /approvals/{id}/approve|deny (exact digest + expiry).
- GET /devices; POST /devices/pair; DELETE /devices/{id}; scoped /device/heartbeat.
- GET /connectors; POST /connectors/{id}/disconnect; GET /usage; GET /audit.
- POST /call/request; POST /call/{id}/hangup (owner-only).
- GET /events?after=<event-id> SSE or authenticated WebSocket; GET /settings; PATCH /settings; POST /stop.

All routes versioned, authenticated by default, schema-validated, pagination, rate limits, consistent errors and request correlation. Read-only tokens cannot mutate. Standard error envelope: code, safe message, request_id, retryable. HTTP 409 for conflicting state, 403 for forbidden, 429 quota, 503 unavailable. No raw stack traces to users.

## Events and states
message.received, response.started/chunk/complete/error, mission.created/step.updated, approval.requested/resolved/expired, action.started/succeeded/failed/unknown, job.due/claimed/delivered/failed, device.online/offline, call.state_changed, quota.warning, system.paused.
Events carry timestamp, stable event ID, correlation ID, object ID, version and safe payload. External status transitions only after verification; unknown is explicit. Persist event and state change transactionally where relevant. Reconnect clients with cursor; handle out-of-order or duplicate events.
