# Implementation backlog

Sprint 1 verified locally after review. See PROGRESS.md for scope and verification. IDs stable. Implement sequentially unless dependencies allow independent vertical slices. Each item needs actual test evidence. Do not mark complete from a mock when live verification is required.

| ID | Priority | Item | Depends | Acceptance criterion | Status |
|---|---|---|---|---|---|
| J-001 | P0 | Repo scaffold, .gitignore, env placeholders, CI | M0 | Clean clone bootstraps; no secret files; lint/test jobs | Clean checkout and Compose verified locally |
| J-002 | P0 | API auth, owner profile, health | J-001 | Unauthenticated API denied; protected session works | Clean checkout and login tested |
| J-003 | P0 | SQLite migrations and typed entities | J-001 | Fresh DB and upgrade fixture pass | Fresh, concurrent, upgrade and rollback tests passed |
| J-004 | P0 | Task CRUD & timezone handling | J-002/003 | Create, reschedule, cancel, list; ambiguous time resolved | Local scheduler and migration tests passed |
| J-005 | P0 | Persistent scheduler | J-004 | Restart, lease, retry, dedup, cancel tested | Local scheduler and migration tests passed |
| J-006 | P0 | Skill registry/policy/audit | J-002/003 | Unknown skill/invalid args/denied action cannot execute | Local policy and retention tests passed |
| J-007 | P0 | Conversation API & mock provider | J-006 | Typed intent validated, fixture chat produces real local task | Local grammar, status queries and policy tested |
| J-008 | P0 | Memory CRUD/retention | J-003/007 | Source, edit, delete/export; secret redaction verified | Draft, recall, edit, export, retention and deletion tests passed |
| J-009 | P0 | React dashboard and events | J-002/004/007 | Auth/chat/task/approval/memory screens reflect actual state | Memory focus fixed, Linux Tauri launch and tray actions checked locally. Native memory edit and export, browser smoke and 13 axe samples passed. Windows and hosted CI pending |
| J-010 | P0 | Free Gemini adapter spike | J-007 | Owner-authorized free test, no billing, error mapping | Private setup and SDK tested offline, live request pending |
| J-011 | P0 | Model router/quota limits | J-010 | 429/no-key/no-model handled, no paid fallback | Diagnostic limits tested offline, full cloud routing pending J-010 |
| J-012 | P0 | Telegram bot owner allowlist | J-002/006 | Unauthorized chat denied, deduplicated update | Private setup, owner filter, one-use callbacks and dedup tested offline, live test pending |
| J-013 | P0 | Reminder notifications via Telegram | J-005/012 | Owner receives one opted-in reminder after restart | Synthetic restart, quiet-hours cancellation and consent checks passed, real receipt pending |
| J-014 | P1 | Telegram voice notes | J-011/012 | Audio input normalized, transcription/response verified | Three local queries and opt-in desktop endpoint tested with generated speech, live owner note and broader STT/TTS pending |
| J-015 | P1 | Native calls account & media spike | M2 | Actual outbound/inbound, two-way audio test | Planned |
| J-016 | P1 | Live call bridge | J-015/011 | Speech, barge-in, hangup, quota fallback; resource measured | Planned |
| J-017 | P1 | Device pairing/heartbeat | J-002/006 | Revoke/expired/replay rejected; offline shown | Verified on Linux loopback including dashboard, replay, offline and revoke. Separate-host transport untested |
| J-018 | P1 | Allowlisted PC actions | J-017 | Read status/open permitted app; unsafe path/command denied | Planned |
| J-019 | P1 | GitHub, calendar, Gmail reads | J-006 | Scopes limited, sources verified, disconnect works | Planned |
| J-020 | P1 | Exact-action approval UI and external write skill | J-006/009 | Token binds recipient/content, expiry/replay denied | Planned |
| J-021 | P1 | Mission planning and durable steps | J-005/006/011 | Multi-step resumed after restart; partial result explicit | Planned |
| J-022 | P1 | Docker deploy and backup/restore | M1/M2 | 2 GiB budget measured; TLS/backup/rollback verified | Encrypted native local restore tested with fictional data. Deployment, resource budget, TLS and remote rollback pending |
| J-023 | P1 | Security and release review | J-022 | No critical findings, no exposed secrets or paid defaults | Planned |
| J-024 | P2 | Local model worker | J-017/011 | Qwen/Ollama benchmark, privacy routing and PC offline fallback | Planned |
| J-025 | P2 | Wake word and richer voice | J-016/017 | Explicit opt-in, mic off when disabled, latency measured | Streaming tested with synthetic speech. Physical latency, wake word and live audio pending |
| J-026 | P2 | Specialist agents and skill SDK | J-021 | Scoped workers, reviewer, schema versioning & audit | Planned |

## First sprint
J-001 through J-009: deliver local mock-first core, not an empty dashboard, no external API credential needed. J-010/012 can follow once owner chooses to set up accounts. Native calls are a separate technical spike before commitment to production readiness.

## Desktop and Cortex review scope

Numbers below refer to [FEATURE_IDEAS](../../FEATURE_IDEAS.md), separate from J-IDs. Work starts on a development branch. Windows CI verification remains open.

| ID | Scope | Acceptance | Status |
|---|---|---|---|
| J-027 | 04, 05 | One trusted local service, explicit autostart and removal | Linux checkout, isolated login switch and shutdown verified. Windows pending |
| J-028 | 01–03, 06, 08, 15 | Quick capture, locked presentation, occurrence-level actions and date preview | API, Chromium and Linux X11 exercised. Physical sleep and shortcut conflicts pending |
| J-029 | 09–11, 13, 20, Cortex | Encrypted local records, source-backed graph, handoffs, leads, threads and recovery | Local graph, named threads, correction and recovery tests passed. Screen reader review pending |
| J-030 | 17–19 | Exact preview, gated answers and hold-to-talk | Synthetic API and voice tests passed. Free-tier and hardware checks gated |
| J-031 | 21–24 | Single scheduling owner, acknowledgements, sourced brief and plan-only rehearsal | Two local databases, simulated messaging, brief and rehearsal checked. Real VPS and bot unverified |
| Later | 07 Focus session, 12 Study from mistakes, 14 Estimate versus actual, 16 What fits in 20 minutes | Keep for a future review | Deferred by owner |

## Neural atlas and mission execution
| ID | Dependencies | Acceptance | Status |
|---|---|---|---|
| J-032 | J-029 | Stable volumetric atlas, confirmed path replay and accessible fallbacks | Verified in Linux Tauri and Chromium. Screen reader review pending |
| J-033 | J-030, J-032 | Real speech lifecycle, explicit synthetic preview and cleanup | Browser fixtures passed. Hardware gated |
| J-034 | J-021, J-032 | Durable typed local plans, verified progress, approvals, recovery and controls | Verified locally for three read-only tools |
| J-035 | J-032–034 | Synthetic scale measurements, native/browser review and release evidence | Four SwiftShader sizes measured. Windows, RTX and hosted CI pending |
| J-036 | J-030 | Owner-only first launch, key lifecycle, verified model choice, quotas and offline skip | Local and mock checks passed. Live provider gated |

## Autonomous project missions
| ID | Depends on | Acceptance | Status |
|---|---|---|---|
| J-037 | J-034 | Bounded typed inspection, search, documentation, selected task and memory tools, safe output paths | Local tests passed, review pending |
| J-038 | J-037 | Versioned objective plans, leases, evidence, recovery, scoped approvals, verified Markdown output | Local tests passed, review pending |
| J-039 | J-036, J-038 | Optional single scoped Gemini plan, validation, accounting, no automatic fallback | Mock tests passed, live test gated |
| J-040 | J-038, J-039 | Desktop composer, execution timeline, local deliverable, reproducible demonstration | Linux and browser passed, Windows UI pending |

Acceptance evidence for J-037 through J-040 is in [project agent verification](PROGRESS.md#project-agent-verification). Before any merge, check the pushed commit in CI and review the interface. Follow-up work includes interactive Windows verification, optional owner-authorized Gemini validation and separate scope reviews for additional tool families.

## Live intelligence acceptance

- J-010/J-011/J-039 · Proxy regression, response receipt, quota handling and in-flight revocation tested offline. Owner-only free-tier and synthetic mission checks pending.
- J-025 · Bounded voice sessions and actual capture events implemented. Synthetic tests passed. Physical acceptance and live languages pending.
- J-041 · Multilingual objectives, source discovery and read-only adapters tested with local files and mocked HTTP. Live public reads and direct Google account connections remain unverified.
