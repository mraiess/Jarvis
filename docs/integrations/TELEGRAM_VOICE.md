# Telegram and real-time voice

## Two distinct integrations
1. **Bot channel**: official Bot API for owner messages, voice notes, attachments, reminders and approval buttons. Use owner numeric ID allowlist, long polling initially (no inbound public webhook required); verify callback ownership, deduplicate update IDs.
2. **Native call adapter**: Telegram client account registered separately from owner's own Telegram account, with an authorized phone number. A bot account cannot use phone.requestCall/phone.acceptCall. No third-party number purchases or account changes by default.

Research: [Telegram request call](https://core.telegram.org/method/phone.requestCall), [accept call](https://core.telegram.org/method/phone.acceptCall), [call architecture](https://core.telegram.org/api/calls), [Telegram API ID](https://core.telegram.org/api/obtaining_api_id/), [API terms](https://core.telegram.org/api/terms), [NTgCalls](https://github.com/pytgcalls/ntgcalls), [PyTgCalls private P2P example](https://github.com/pytgcalls/pytgcalls/blob/master/example/p2p_example/example_p2p.py). Private call support is documented, not yet validated on our devices. No guarantees of availability.

## Prerequisites
Owner authorizes account and completes login securely on device. Use separate dedicated client identity and legitimate number; no personal client session sharing. Register API ID/hash; keep API credential and session encrypted/permission-restricted outside Git. OTP and two-factor auth entered interactively and never logged. Pin compatible library versions after test; check official terms and account privacy settings. Only owner can call/receive calls, no bulk or unsolicited call behavior.

## Media pipeline
```
Owner Telegram native call
   <-> MTProto signaling + PyTgCalls/NTgCalls media
   <-> PCM frame adapter (sample-rate conversion, VAD, buffering)
   <-> Gemini Live eligible speech-to-speech session
   <-> Jarvis context + policy-controlled tools
```
TTS/STT fallback can use separately configured providers or local PC; never substitute a recording for live response. Use audio format negotiation per actual library/API, normalize PCM and handle jitter/overruns. Stream both directions; implement turn interruption/barge-in, echo cancellation as needed, flush playback queues on cancellation. Terminate both sessions on either-party hangup, timeout or disconnect. Do not keep microphone active after call.

## Call lifecycle
Idle → ringing inbound/outbound → accepted → connecting → connected → ending → ended; rejected/busy/timeout/provider failure are terminal states with reason. Cap one concurrent call. Reject non-owner before processing media. Outbound call only on a user request or explicit opted-in reminder rule; quiet hours, cooldown, one attempt, no repeated dialing. Show upcoming rule and provide disable/stop.

## Proof-of-concept gates (before full integration)
- Separate authorized identity, Linux x86_64 installation with pinned version, no secrets committed.
- Make test native outbound call to owner; accept and hang up on phone.
- Owner makes inbound call; adapter accepts only allowlisted caller.
- Verify two-way audio (not just a connected status) using short generated test tone or spoken fixture, owner consent. No recordings unless opted in; delete fixture captures.
- Integrate Gemini Live and demonstrate two-way speech, interruption, hangup, reconnect and clean teardown.
- Measure memory, CPU, latency, network stability and quota on t3.small. Test iOS/Android/desktop client where owner has them. Reject unauthorized or repeated calls, test mock incoming update and quiet hours.
- Document observed limitations. If native calls fail, continue bot voice notes and optional HTTPS Mini App voice session with explicit notification invitation. Do not imply that notification is an actual native call.

## Bot commands
/start (owner enrollment), /help, /status, /tasks, /remind, /cancel, /call (when enabled), /pause, /resume. Natural language also supported; confirmation for external actions and call settings. Keep HTML/Markdown escaped and file limits enforced.

## J-012 command adapter

The [local adapter](../../apps/api/jarvis/telegram.py) uses the [Bot API update contract](https://core.telegram.org/bots/api#update), [long polling](https://core.telegram.org/bots/api#getupdates) and [sendMessage](https://core.telegram.org/bots/api#sendmessage). The local app starts no bot. `make test` uses a synthetic HTTP transport. No account or real send has been verified.

- `make configure-telegram` creates the private settings using hidden prompts. It never polls or overwrites a file. An optional private `.env.telegram` file (0600) supplies `TELEGRAM_OWNER_ID` (your numeric account ID), `TELEGRAM_BOT_TOKEN` and optional `TELEGRAM_TIMEZONE` (defaults to Africa/Casablanca). Keep these values out of Git and chat. Use a dedicated bot without another consumer or webhook.
- `PYTHONPATH=apps/api uv run --frozen --extra telegram python -m jarvis.telegram` checks local syntax only. This cannot establish ownership or verify a token.
- Only after authorizing live polling and owner replies, add `--poll-and-reply`. This consumes updates and may reply to recent messages. Ctrl+C stops the poller. Commands can read your tasks, add or cancel a reminder, pause or resume jobs. Do the first test on a synthetic database. Commands do not authorize arbitrary destinations.
- The adapter accepts fresh private owner text with matching chat and sender IDs, and ignores groups, forwarded messages and other bots. Callbacks are accepted only for the private reminder flow below. It commits the update ID and local changes before attempting one reply. An uncertain response is left unconfirmed to prevent duplicate sends. A connection error stops the poller. Confirm the result privately before restarting.
- The web dashboard and bot use the same local SQLite path when launched from the same checkout. Compose has separate storage. Only the local mock worker is part of the default run.

## J-013 optional private reminders

Verified with a simulated Bot API only. The default run starts no Telegram process. The command bot alone also leaves reminders local.

- After separate owner authorization, the native Python poller accepts an additional `--allow-reminders` flag together with `--poll-and-reply`. This enables the private command `/notify YYYY-MM-DDTHH:MM Title`. A future unambiguous date, owner identity and both flags are required. This immediately creates a local reminder. Ordinary dashboard reminders and `/remind` remain local.
- Check the preview of the exact message, destination, time and quiet hours. Choose **Send once** within five minutes and before the reminder is due. **Keep local**, expiry or an unconfirmed preview leaves the local reminder in place. Buttons may remain visible after use. A second press cannot change the decision. The dashboard shows **Telegram review** until a decision, revocation or expiry.
- The adapter uses [inline buttons](https://core.telegram.org/bots/api#inlinekeyboardbutton), [private callbacks](https://core.telegram.org/bots/api#callbackquery) and [callback answers](https://core.telegram.org/bots/api#answercallbackquery). A decision requires the same owner, private chat, bot, Telegram message ID, preview text, pending occurrence and original settings. Each button uses a different random value. Only hashes are stored, and a decision or revocation clears them.
- Upgrading from database version 6 revokes outstanding Telegram sends that lack the new confirmation. Local tasks and completed deliveries are preserved. Check Tasks before requesting any replacements.
- Keep the local worker and poller running against the same database. Worker delivery unlocks one notification for that exact occurrence. The poller checks the owner, bot, title, time, timezone, quiet window and stop state before dispatch. It never uses a destination from chat text.
- Default quiet hours for scheduled messages are 22:00 through 06:59 in Africa/Casablanca. Configure `TELEGRAM_QUIET_START` and `TELEGRAM_QUIET_END` as distinct whole hours from 0 to 23. A pending request expires 24 hours after its due time. Changing the schedule or quiet policy requires fresh consent.
- During quiet hours, `/tasks` lists deferred notifications, even after local delivery. Use `/cancel TASK_ID` to revoke a pending send and preserve the delivery history.
- Cancel, edit, Stop jobs or **Revoke Telegram** prevent a pending send. Stop jobs also cancels pending approvals. Resume does not restore revoked sends. An in-flight send may still arrive. Confirmed means Telegram returned a message ID and the correct private chat. It does not establish that the owner read the message. Interrupted attempts stay unknown and are never resent automatically.
- In Settings, check the last poll and any uncertain replies. In Tasks and Activity, distinguish local delivery from Telegram confirmation. No bot is included in Compose.

## J-014 optional English voice queries

The [voice adapter](../../apps/api/jarvis/voice.py) supports three short English phrases. The input is a Telegram voice note and the response is text. It has only been tested with generated English speech and a simulated Bot API.

| Say | Response |
| --- | --- |
| System status | Whether jobs are enabled and the worker has checked in recently |
| List tasks | Number of pending local reminders, without their titles |
| Help me | The supported phrases |

Recognition can mistake other speech for these phrases. Speech cannot trigger a skill, create a reminder or approve a send. No computer microphone is opened. JARVIS saves no audio or transcript to its database or to a file. Telegram still handles the original note and the reply. This path does not use a cloud model, synthesize a spoken response or support native calls.

1. For the offline check, install FFmpeg with Opus support and run `make test-voice`. The optional dependencies include PocketSphinx 5.1.1 and a test-only eSpeak NG library. Compiling PocketSphinx on Linux may require a C compiler and CMake. No bot configuration is needed for tests.
2. To check private configuration offline after configuring the bot, use `PYTHONPATH=apps/api uv run --frozen --extra telegram --extra voice python -m jarvis.telegram --allow-voice-queries`. This initializes the recognizer without polling.
3. Only after explicit permission for live polling, downloading voice notes and replying to the owner, add `--poll-and-reply`. Leave `--allow-voice-queries` out to disable media downloads. Stop jobs suspends voice queries. Ctrl+C stops the poller.

The adapter checks the owner, private chat, update age, duplicate ID, duration and size before [getFile](https://core.telegram.org/bots/api#getfile). It accepts a restricted subset of [voice notes](https://core.telegram.org/bots/api#voice) with full metadata, a matching file identity, a relative voice path and mono Ogg Opus audio. Limits are 10 seconds and 512 KiB. Downloads use a fixed Telegram host with redirects disabled. [FFmpeg](https://ffmpeg.org/ffmpeg-protocols.html#pipe) accepts only a pipe and normalizes to 16 kHz signed 16-bit mono PCM. [PocketSphinx](https://pocketsphinx.readthedocs.io/en/latest/pocketsphinx.html#pocketsphinx.Decoder) uses a fixed local grammar. Real phone formats, accents, recognition quality and Telegram receipt are still unverified.

## Desktop microphone

The optional desktop endpoint reuses the three read-only English queries. `make run-voice` enables it for this run without starting Telegram polling. The authenticated client sends 16 kHz mono signed PCM16 to `POST /api/v1/voice/query` with the standard request header. The API refuses paused jobs, oversized input, concurrent decoding and unsupported media. Audio is limited to ten seconds in memory. No recording, transcript or response is saved. Audio is processed by the configured API host. Keep the feature off when forwarding to a server unless you intend to send that audio there.
