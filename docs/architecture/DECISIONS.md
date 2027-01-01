# Decision log

Date: 2026-12-31. This log distinguishes decisions from untested proposals and open items.

## Accepted
- ADR-001: Jarvis is hybrid (voice, chat, automation, PC/VPS, real-time calls). Private single-owner project.
- ADR-002: Gemini primary cloud intelligence for V1: Flash-Lite default and Flash for complex reasoning. AI Studio existing project Free tier and quota dashboard verified on 2026-12-31; actual inference not tested. Use eligible free tier; no autonomous paid upgrades. Optional local model postponed, architecture still provider-agnostic.
- ADR-003: Telegram is the mobile interface. Owner wants genuine inbound/outbound calls. Standard bot cannot make native private calls; dedicated legitimate account and P2P adapter are the candidate path, conditional on proof.
- ADR-004: Existing 2 GiB Ubuntu VPS hosts core and scheduler. PC/GPU optional for heavy local tasks; no claim of control when PC off.
- ADR-005: Documentation-first, only Markdown now. Code later after owner direction.
- ADR-006: Secure scoped skills, human approval for consequential actions, audit and emergency stop. No unrestricted shell, external action or paid service by default.

## Proposed (validate during implementation)
- ADR-007: React/TypeScript/Vite, Python/FastAPI/SQLite/Docker Compose, event stream, small core + worker. Prefer simplicity and measure resource usage. Revisit storage if concurrency warrants.
- ADR-008: Separate bot adapter, native call worker, desktop connector, and configurable model router. Long polling initially; outbound paired PC connection.
- ADR-009: Native voice path PyTgCalls + NTgCalls + Gemini Live. Check actual versions, API quota, sample formats, bidirectional compatibility and authorizations before calling feature complete.
- ADR-010: Dark minimal command center, cyan accent, accessible and responsive.

## Open decisions / prerequisites
- Actual Google AI Studio inference and Live smoke tests; existing Free tier/quota dashboard verified and two keys exist in account, no key resides in repo; no billing authorization. See docs/ai/API_ACCESS.md.
- Dedicated Telegram identity/second number, owner allowlist, consent and safe ringing windows; feasibility of P2P tests.
- Voice language/personality (Darija recognition and pace benchmark; prefer natural, dry voice).
- Dashboard access method (private tunnel/HTTPS domain), auth choice, backup destination, retention policy.
- Which read-only integration first beyond bot; account scope and project targets.
- Local agent platforms/support: Linux initially likely, Windows later; tool allowlist and directory permissions.
- Budget: no new fees by default; AWS credit exhaustion/migration contingency.
- Project visual identity beyond Jarvis working name, branding/licensing if ever distributed publicly.

## Primary reference links
- [Google Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing), [billing setup](https://ai.google.dev/gemini-api/docs/billing), [Gemini Live API](https://ai.google.dev/gemini-api/docs/live).
- [Telegram Bot API](https://core.telegram.org/bots/api), [phone.requestCall](https://core.telegram.org/method/phone.requestCall), [phone.acceptCall](https://core.telegram.org/method/phone.acceptCall), [calls overview](https://core.telegram.org/api/calls), [API terms](https://core.telegram.org/api/terms).
- [NTgCalls](https://github.com/pytgcalls/ntgcalls), [PyTgCalls private P2P example](https://github.com/pytgcalls/pytgcalls/blob/master/example/p2p_example/example_p2p.py).
- [Ollama Qwen3](https://ollama.com/library/qwen3).

Re-check current provider docs before implementation; specs describe intended architecture, not tested behavior.

## Prototype implementation

- ADR-011: Use uv lockfiles, Node 24 and Vite for the local prototype. SQLite transactions atomically record mock delivery and job state. External side effects require a separate verification protocol before enabling connectors.
- ADR-012 — Claim a reminder for 30 seconds, then recheck its lease token and pause state in the local delivery transaction. Retry a transient failure after 2, 4 and 8 seconds, with four total attempts. Coalesce missed repeats into one local delivery and retain the original fixed-second cadence. Stop revokes leases and cancels outstanding approvals. Resume restarts eligible reminders.
- ADR-013 — Run Telegram polling as a separate owner-invoked process. Use a private sender and chat allowlist, a durable update cursor and one dispatch attempt per opted-in occurrence. Preserve uncertain outcomes across restarts for manual review.
- ADR-014 — Isolate the Gemini diagnostic from application chat. Reserve each attempt in the local database before calling the SDK and retain the reservation on interruptions. Diagnostic success alone cannot authorize sending user content.
- ADR-015 — Creating a local reminder and approving a Telegram send are separate decisions. Keep a five-minute single-use button challenge bound to the bot, owner chat, original preview, exact occurrence and policy. Stop, changes, denial or expiry revoke the send. Keep local delivery independent.
- ADR-016 — Keep short voice queries local and read-only under a separate opt-in. Restrict PocketSphinx to three phrases and FFmpeg to bounded pipe input. Send text replies only. This path requires no model key or persistent speech service. The optional PocketSphinx installation measured 38 MiB on the Linux development host. It is excluded from the default runtime and Docker images.
- ADR-017 — Start device pairing independently of the live provider and native call gates. Keep this prototype on loopback. A one-time invite and explicit fingerprint match enroll an Ed25519 verification key. Accept only signed, fresh Linux health reports and persist the latest timestamp to reject replays across restarts. The foreground client opens no port and accepts no actions. Cross-host operation needs private transport and its own acceptance test.
- ADR-018 — Test native local backup and recovery independently of hosted deployment. A snapshot uses SQLite online backup, strips active grants, pauses jobs and encrypts the copy using the existing cryptography library. Restore publishes only to a new file after authentication and database checks. Keep the source untouched. Restrict the prototype to small databases with the current schema.
- ADR-019 — Use a Tauri 2 client on Windows and Linux. FastAPI serves the production React build and its authenticated API from the same IPv4 loopback origin. This keeps the existing cookie, origin and request-header checks. The packaged page only waits for local health. The remote webview has no granted native capabilities. Navigation stays on the selected loopback port and bundled origin. Keep tray actions and the show shortcut in Rust. A separately managed backend means desktop exit leaves the worker alone. The desktop dependencies stay off the server. A future private tunnel can terminate on the same loopback port after owner setup and a separate transport review.
- ADR-020 — Compare the browser timezone offset with Python zoneinfo at the first authenticated snapshot. WebKit and the host disagreed about Africa/Casablanca during review. Fall back to a visible UTC clock and UTC inputs for that page load on disagreement. Keep the chosen zone stable while a form is open. Updated future timezone rules still require current OS and browser data.
- ADR-021 — Keep private content on the PC. SQLite triggers encrypt private fields with Fernet under a per-vault random key. Store the key outside SQLite with Windows DPAPI or Linux Secret Service when selected, otherwise inside a user-only directory with mode 0700 and a file with mode 0600. A missing key must fail closed. Backups wrap the key with the database under the separate passphrase. Encryption protects a copied database. Processes with access to the unlocked account can still access the data.
- ADR-022 — Keep one graph projection over the original SQLite rows. Typed edges carry direction, timestamp, provenance and confirmation. Retain author control over consolidation and distinguish observed provider context from inferred relationships.
- ADR-023 — Use a separate scheduler-only entry point with explicit per-task transfers. Keep the PC hold on lost receipts and require reconciliation with the same destination. Local Stop jobs controls the local host. Server pause requires a separately authorized server action.
- ADR-024 — Use a verified checkout launcher for one-click startup. A native release binary can still attach to an existing backend. Autostart is optional and closing the desktop client leaves a supervised worker available.
- ADR-025 — Keep normal chat local. Cloud requests require a recent model and key check, explicit server opt-in, expiring exact-text approval and a budget reservation. Treat returned text as untrusted content.
- ADR-026 — Draw local anatomy in a lazy Three.js chunk. Stable project and record seeds locate selectable points. Confirmed geometry and signed-in revision-checked activity are separate from decorative anatomy. Cap background link density and keep 2D and List operational.
- ADR-027 — Store wizard credentials in individually replaceable vault slots, encrypted under the local vault and outside SQLite. Approval is scoped to one fixed diagnostic or a single preview. A successful response establishes model connectivity only. Restores exclude the credential and start offline.
- ADR-028 — Use revision-bound read-only mission tools and two worker threads in the existing service. Save goals and proofs encrypted, then reconstruct evidence from current sources. Keep authorization, attempts and version history. The optional one-use evidence question runs only from an owner preview.
- ADR-029 — Keep an optional model on the planning boundary. Bind one exact prompt, provider slot and verified model to a short-lived mission grant. Validate a versioned read DAG against a closed tool set. The worker owns argument construction, evidence verification and the sole approved file creation. This keeps project contents local and makes provider failure visible without another request.
- ADR-030 — Reuse the worker, SQLite leases and encryption for project evidence. Record write intent before exclusive creation and verify the bytes before committing the final receipt. A restart with uncertain intent can only reconcile an exact existing file. Missing or conflicting output requires owner review. No new daemon or index.
- ADR-031 — Honor HTTP proxy settings with the supported SOCKS dependency. Refuse Live connections when proxy policy cannot be preserved. Keep HTTP response evidence separate from account and billing checks.
- ADR-032 — Issue short-lived voice tickets on the authenticated PC. Keep one capture lock, revalidate session and key on each outbound provider frame, use bounded PCM buffers and store only aggregate quota metadata. The optional SDK adapter has no tools.
- ADR-033 — Use approved local JSON projections for private service data and exact, configured GET destinations for public reads. Persist an audit marker before the single network read. Recheck the encrypted snapshot and its digest locally. This avoids silent refetch and does not add a crawler, OAuth service or persistent audio daemon.
