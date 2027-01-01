# Your JARVIS checklist

**Review `feat/jarvis-live-intelligence` offline first.**

Use the [launch and validation guide](docs/operations/LIVE_INTELLIGENCE.md). Keep Gemini Live disabled and use `make test-voice` for generated audio. To check a calendar brief, use the fictional JSON example and select that local file in Missions.

When you want a live test, first check billing is disabled and the exact model has free quota for your project. Enter your key privately in Settings. The connection probe, synthetic planning request and Live session each have their own authorization. A successful probe cannot verify billing. Physical microphone and playback checks are optional and separate.

## Local mission checklist

1. Run `make agent-demo` from this branch. Check the five findings and compare the report with the copied Studio project. No personal files or API key are needed.
2. Use the [launch instructions](docs/operations/PROJECT_AGENT.md) to configure a small project and a separate private local output folder. Keep synced directories out of both lists. Open **Missions → Project agent**, choose the project and output, and check the exact permissions. Keep **Local** selected for offline use.
3. Try Pause, Resume and Chat. Check the report path and verification receipt. Reports are plaintext. Only include records you can safely copy there.
4. Before any merge, review the interface and check the exact branch commit in CI. Interactive Windows validation and any live provider test are separate. Authorize a provider test only if desired, after checking free use for your own project. Enter credentials privately in **Settings → Integrations**.

## Existing installation

 No hosted account is needed. If you already have data, [back it up and choose a key store](docs/operations/CORTEX.md#protect-an-existing-installation) before opening it with this version.

After login, choose **Skip · Use offline** to try the atlas without an account at a model provider. To enable text answers later, follow [private setup](docs/operations/NEURAL_ATLAS.md#private-setup). Use a dedicated free project with billing disabled. Never paste a key in chat.

## 1. Start the app

On Linux, open a terminal in the repository root. You need Python 3.12–3.14, uv, Node 24, npm and Make. I verified the steps below with a temporary owner account.

```bash
make setup
make init
make run
```

- **Setup** installs the locked dependencies. The first installation may need internet access.
- **Init** asks for your password twice. Choose a unique password of at least 12 characters. Only a salted hash is written to the private `.env` file. Skip this step if your checkout already has working login settings.
- **Run** builds the dashboard and starts the API and worker. Open [JARVIS on this computer](http://127.0.0.1:18743) and sign in. Keep the terminal open while using reminders.

For later starts use `make start`. After code changes use `make run`. Press Ctrl+C to stop both processes. If the port is occupied, use `JARVIS_PORT=18744 make run` and open the address printed in the terminal.

### Open the desktop window

You can reuse the foreground service or let the launcher start one. On Linux install stable Rust, WebKitGTK 4.1 and the remaining [platform prerequisites](README.md#linux). In a second terminal at the project root, run the following.

```bash
make desktop-build
make desktop
```

Use [the PowerShell steps](README.md#windows) on Windows. If you selected another port, set the same `JARVIS_PORT` for the app and server. The server can also be used directly from your browser.

1. Compare [the desktop view](docs/design/screenshots/linux-orb.png), [conversation](docs/design/screenshots/linux-chat.png) and [command palette](docs/design/screenshots/linux-commands.png) with your display. Try Ctrl+K, arrow keys, Enter and Escape. Ctrl+B collapses navigation and Ctrl+I toggles wide-screen chat context.
2. Minimize the native app and try Ctrl+Alt+J. With a visible tray, enable Close to tray, close the window and reopen through Settings. Quit the desktop client when finished. The server stays running. Sign out before leaving a shared device.
3. If you want microphone input, restart the server with `make run-voice` on Linux. Click the mic and say “system status”, “list tasks” or “help me”. Click again to submit or press Escape to cancel. Audio goes to the API host. Playback depends on a local English voice.
4. Confirm Windows launch, hardware audio and desktop shortcuts on the intended computer. Review the interface and require passing hosted core and desktop checks before merging. No VPS or provider account is needed.

### Try Cortex before enabling integrations

1. For a menu shortcut, use `make install-desktop` on Linux. Try Ctrl+Alt+Space from another app. Preview a reminder and save it. Use Settings to test startup or shutdown. Try Ctrl+Shift+L before sharing your screen.
2. Create two records in the same project, including a fact about an invoice. Connect them from the inspector. Search for “facture” with Concepts enabled. Compare highlighted records to the numbered sources. Test List, pinning, archiving and a date filter.
3. Add a handoff and link a task. Ask “Where was I?” in that project's thread. Save a different value for the same subject and check both sources before choosing how to proceed.
4. Check the Inbox after snoozing and relaunching. Look at Delivery history. Run an evidence brief on two test records, check the citations, then pause and replan a second run. Check that Stop Jobs holds active missions.
5. Review [native Cortex](docs/design/screenshots/linux-atlas.png) and [quick capture](docs/design/screenshots/linux-capture.png). Verify a real Windows launch, tray, shortcuts, microphone and sleep/wake cycle before signing off. Keep the branch separate until review and CI pass.

## 2. Try a private demo

Use fictional data. Your local SQLite database and downloaded exports contain readable text.

1. Check that **Worker** shows **Online** in Overview. If the footer shows UTC, use UTC for reminder times during this session.
2. Enter **Remind me in 15 seconds to review my notes** and press Enter. In Activity, expect one **Delivered locally · mock** entry. This is a local record. Your phone will stay silent.
3. Create another reminder in Tasks. Reschedule it and then cancel it. Confirm that the cancellation survives a restart.
4. Type `Remember Course: Physics` in Chat. Review the draft, then choose **Save memory**. Type `Recall Course` to find and edit it. Choose **Forget**, then **Deny** to keep it. Repeat and choose **Approve deletion** to remove it. Any file you exported earlier is separate. In the desktop app, **Export JSON** writes to the JARVIS folder inside Downloads. It contains plaintext. On Linux, that folder must be private to your account.
5. Use **Stop jobs** to pause delivery and cancel pending approvals and Telegram sends. **Resume jobs** reactivates pending local reminders. An already dispatched message may still arrive.

See [local setup](docs/operations/LOCAL_RUN.md) for the Docker alternative, test commands and more chat examples. Keep one database per running installation. Avoid opening a newer database with the older Sprint 1 code.

## 3. Rehearse recovery before using personal data

On the native Linux version, use `make backup` with a separate passphrase and keep that passphrase private. Try `make restore` with the new archive. It creates a separate database with private text encrypted, a new key reference and jobs paused. The original stays in place. Review any overdue tasks before resuming. The current limit is 32 MiB and the schema must match. Follow [the recovery and rollback guide](docs/operations/DEPLOYMENT.md#j-022-manual-recovery-for-the-native-local-app). Old archives can retain deleted facts.

## 4. Optional Linux device check

This feature runs on the same computer and requires no external account. You can skip it.

1. In **Devices**, enter a label and choose **Create pairing code**. The code is private, appears once and expires within five minutes.
2. Open another terminal in this checkout. Run `make pair-device` and paste the code at the hidden prompt. If you changed the port, set the same `JARVIS_PORT` for the device commands.
3. Compare the whole fingerprint in the terminal with the dashboard. Choose **Fingerprints match** only if identical. Otherwise cancel the pairing.
4. Run `make device` in that terminal. Expect an online indicator, CPU count and load average. Press Ctrl+C to disconnect. After 35 seconds and the next dashboard refresh, the status should be offline and the measurements hidden.
5. **Revoke device** blocks future reports. Keep the private `.jarvis-device.key` file out of Git, backups shared with others and chat. See [pairing and removal](docs/integrations/SKILLS_AUTOMATION.md#j-017-local-linux-pairing).

## 5. Decide whether to enable anything else

You can leave everything below disabled.

| Service | Your decision |
| --- | --- |
| Gemini | Verify the intended project, key, model, current free quota and disabled billing privately in AI Studio. In Settings choose Manage integrations, then save your key in the masked field. Then decide whether to authorize **one synthetic text request**. Read [the diagnostic instructions](docs/ai/API_ACCESS.md#j-010-local-probe). |
| Telegram | Choose a dedicated bot and verify your own numeric account ID. Use `make configure-telegram` locally. Decide whether to authorize private command replies. Scheduled messages require a separate opt-in and a **Send once** confirmation on each reminder preview. **Keep local** leaves the dashboard reminder in place. Read [the bot setup](docs/integrations/TELEGRAM_VOICE.md#j-012-command-adapter). |
| Voice notes | Try `make test-voice` offline with FFmpeg installed. For a live trial, decide separately whether the bot may download short private voice notes. Read [the supported phrases and limits](docs/integrations/TELEGRAM_VOICE.md#j-014-optional-english-voice-queries). |
| Native calls | No action yet. Native calls require a later test with a separate account. Keep your personal session private. |
| Publishing | Decide separately if you want the branch pushed, merged or deployed. |

The two configure commands use hidden prompts, create separate ignored files readable only by you, and never contact the services. They verify input format only.

Keep passwords, API keys, bot tokens and login codes out of chat and Git. If you need help, share the error category and the step you were on. Leave out credentials, raw logs and private messages.

[See what I built and tested](WHAT_I_DID.md)
