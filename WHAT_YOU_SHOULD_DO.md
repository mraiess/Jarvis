# Your JARVIS checklist

The local prototype needs one private login. You can try it without any cloud accounts.

## Try the local app

1. Follow [local setup](docs/operations/LOCAL_RUN.md) on the feature branch. Choose a unique password and keep your local configuration out of Git.
2. Start the API and worker, then sign in. Use fictional data until you are satisfied with the local checks.
3. Create a reminder a minute ahead in Tasks. Check the displayed time and open Activity after it is due. Expect a single local delivery.
4. Create a second reminder and cancel it. Verify it stays cancelled after a restart.
5. Save a fictional fact in Memory, edit it and forget it. Sign out when finished.

## When you want live services

- **Gemini** — confirm the intended project is still on the free tier with billing disabled. Review [the smoke test](docs/ai/API_ACCESS.md) before authorizing a single synthetic request.
- **Telegram** — decide whether to enable an owner-only bot and authorize a test message to yourself. Calls require a separate account and a later media test.
- **Publishing** — decide separately whether to push this branch or deploy anything.

Keep passwords, API keys, bot tokens and login codes out of chat and Git. Nothing in this checklist requires buying a service or enabling billing.
