# Your JARVIS checklist

**Start with the local version.** It needs one owner password and no cloud accounts. The latest work is on `feat/jarvis-local-recovery` in this checkout. It includes the reviewed Sprint 1 app, optional Sprint 2 tools, read-only device pairing and local recovery. The implementation commits are local.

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

## 2. Try a private demo

Use fictional data. Your local SQLite database and downloaded exports contain readable text.

1. Check that **Worker** shows **Online** in Overview.
2. Enter **Remind me in 15 seconds to review my notes** and press Enter. In Activity, expect one **Delivered locally · mock** entry. This is a local record. Your phone will stay silent.
3. Create another reminder in Tasks. Reschedule it and then cancel it. Confirm that the cancellation survives a restart.
4. Type `Remember Course: Physics` in Chat. Review the draft, then choose **Save memory**. Type `Recall Course` to find and edit it. Choose **Forget**, then **Deny** to keep it. Repeat and choose **Approve deletion** to remove it. Any file you exported earlier is separate.
5. Use **Stop jobs** to pause delivery and cancel pending approvals and Telegram sends. **Resume jobs** reactivates pending local reminders. An already dispatched message may still arrive.

See [local setup](docs/operations/LOCAL_RUN.md) for the Docker alternative, test commands and more chat examples. Keep one database per running installation. Avoid opening a newer database with the older Sprint 1 code.

## 3. Rehearse recovery before using personal data

On the native Linux version, use `make backup` with a separate passphrase and keep that passphrase private. Try `make restore` with the new archive. It creates a separate plaintext database with jobs paused. The original stays in place. Review any overdue tasks before resuming. The current limit is 32 MiB and the schema must match. Follow [the recovery and rollback guide](docs/operations/DEPLOYMENT.md#j-022-manual-recovery-for-the-native-local-app). Old archives can retain deleted facts.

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
| Gemini | Verify the intended project, key, model, current free quota and disabled billing privately in AI Studio. Use `make configure-gemini` locally. Then decide whether to authorize **one synthetic text request**. Read [the diagnostic instructions](docs/ai/API_ACCESS.md#j-010-local-probe). |
| Telegram | Choose a dedicated bot and verify your own numeric account ID. Use `make configure-telegram` locally. Decide whether to authorize private command replies. Scheduled messages require a separate opt-in and a **Send once** confirmation on each reminder preview. **Keep local** leaves the dashboard reminder in place. Read [the bot setup](docs/integrations/TELEGRAM_VOICE.md#j-012-command-adapter). |
| Voice notes | Try `make test-voice` offline with FFmpeg installed. For a live trial, decide separately whether the bot may download short private voice notes. Read [the supported phrases and limits](docs/integrations/TELEGRAM_VOICE.md#j-014-optional-english-voice-queries). |
| Native calls | No action yet. Native calls require a later test with a separate account. Keep your personal session private. |
| Publishing | Decide separately if you want the branch pushed, merged or deployed. |

The two configure commands use hidden prompts, create separate ignored files readable only by you, and never contact the services. They verify input format only.

Keep passwords, API keys, bot tokens and login codes out of chat and Git. If you need help, share the error category and the step you were on. Leave out credentials, raw logs and private messages.

[See what I built and tested](WHAT_I_DID.md)
