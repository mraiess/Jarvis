# Your JARVIS checklist

The local prototype needs one private login. You can try it without any cloud accounts.

## Try the local app

From the repository root on `feat/jarvis-m1-core`, use Python 3.12–3.14, uv, Node 24, npm and Make.

```bash
make setup
make init
make run
```

1. At `make init`, enter a unique password twice. Only its salted hash goes in the private `.env` file. If you already configured this checkout, skip `make init`.
2. Open [JARVIS](http://127.0.0.1:18743) and sign in. The launcher runs both the API and worker. Use fictional data until you are satisfied with the local checks.
3. Type **Remind me in 15 seconds to review my notes** in Overview and press Enter. Open Activity. Look for one **Delivered locally · mock** entry after it is due.
4. Create a second reminder and cancel it. Verify it stays cancelled after a restart.
5. Save a fictional fact in Memory and edit it. Choose **Forget** and then **Deny** to keep it. Repeat and choose **Approve deletion** to remove it. Sign out when finished. Press Ctrl+C in the terminal to stop both services. Start them again with `make start`, or `make run` to rebuild after changes. See [local setup](docs/operations/LOCAL_RUN.md) for alternatives.

## When you want live services

- **Gemini** — confirm the intended project is still on the free tier with billing disabled. You can run `make test-gemini` offline. Review [the smoke test](docs/ai/API_ACCESS.md) before authorizing a single synthetic request.
- **Telegram** — review the [private bot setup](docs/integrations/TELEGRAM_VOICE.md#j-012-command-adapter) and decide whether to enable an owner-only bot and authorize a test message to yourself. Calls require a separate account and a later media test.
- **Publishing** — decide separately whether to push this branch or deploy anything.

Keep passwords, API keys, bot tokens and login codes out of chat and Git. Nothing in this checklist requires buying a service or enabling billing.
