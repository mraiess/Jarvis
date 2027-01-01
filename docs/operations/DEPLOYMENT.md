# Deployment and operations

## Target resources
Existing AWS Ubuntu 24.04 x86_64 t3.small, 2 vCPU / 2 GiB RAM, 20 GiB gp3. It uses limited free-plan credits; verify real balance and plan before deployment. No additional paid cloud resources, GPU instances, Elastic IP, load balancers or paid databases by default. No hard-coded public IP; instance address can change. PC optional heavy worker RTX 3050 8 GB. Core must function without it.

## Deployment plan (not performed)
1. Build/run app locally with mock adapter; verify tests.
2. Container build (multi-stage frontend, pinned Python dependencies, non-root). Docker Compose services API, worker, Telegram bot, static web; calls optional profile. SQLite data volume, local encrypted backups; health checks, restart policies, limits.
3. Configure secret file on host/approved secret store. Examples only in repository: model ID, `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_OWNER_ID`, optional native Telegram API credentials/session path, auth secret, allowed origins, paid-model flag. Never paste secrets into chat or commit. No credentials required for mock mode.
4. Access V1 dashboard private via secure tunnel/HTTPS, avoid publicly exposing API/db/dev ports. Enable only chosen firewall openings after user approves; SSH restricted to known IP. TLS cert/domain decisions separate. Use secure outbound device pairing and Telegram long polling.
5. Start one worker, check health/readiness and DB migrations, test scheduled persistence over restart, log rotation. Install native call worker only after prerequisites and proof.
6. Configure resource limits; measure real CPU/RAM/disk/network. Limit concurrent jobs/calls and keep disk headroom. Heavy inference on PC or cloud API, never assume VPS can handle it. Use a conservative swap policy only if needed and approved.

## Operational budget
Owner's free plan is limited by remaining credits and expiry; monitor official balance/usage periodically, warn near depletion; preserve migration/backup window. AI free quota separate from AWS credits. Do not auto-enable billing, use subscription workarounds, or launch new cloud services. Outbound network and persistent storage can consume credits. Use basic monitoring and capped logs.

## Reliability
- Nightly encrypted SQLite consistent backups and retention (initial 7 daily copies subject to space). Keep at least one authorized off-host copy and verify restore.
- Use schema version, pinned image tags and rollback procedure. Do not roll back database without compatible migration/backup.
- Health checks distinguish dependencies degraded vs core dead. Recovery on restart without duplicate notifications.
- Logs without prompts/tokens/session data; rotate and cap. Alerts for low disk, memory pressure, repeated job failure, quota exhaustion, device offline when critical.
- Document manual stop, start, upgrade, rollback, restore, revoke tokens, rotate keys and decommission. Disable credentials before server destruction. Plan migration before credit expiry.

## J-022 manual recovery for the native local app

The [recovery utility](../../apps/api/jarvis/recovery.py) uses the [SQLite online backup API](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup), an in-memory copy and [Fernet with an Argon2id-derived key](https://cryptography.io/en/latest/fernet/#using-passwords-with-fernet). The format uses a random salt per archive, a versioned header and a 64 MiB Argon2id memory setting. The current implementation limits the source database to 32 MiB because the whole snapshot must fit in memory. This is for a small Linux installation. It requires SQLite serialization support and the same schema version on restore. Docker volumes, scheduled backups and off-host copies have separate acceptance gates.

### Create a snapshot

1. Use the checkout running your native app and the same `JARVIS_DB` setting. Run `make backup`. The app can stay open. The command reads committed transactions and leaves the original jobs running.
2. Enter a unique backup passphrase of 16–256 characters twice in the hidden terminal prompt. Store it separately from the archive. The owner login password cannot recover a forgotten backup passphrase.
3. The output is a private `.jbackup` file in `backups/`. It includes local tasks, delivery history, messages, unexpired memories and audit records. It excludes configuration files, active login sessions, device identities, heartbeat state and outstanding permission grants. The backup command does not upload or prune anything.
4. Use only trusted archives you created. Restrict access to the directory. Older snapshots can still contain memories or conversations you have since deleted. Retire obsolete archives separately after verifying replacements. The target policy of seven daily snapshots is not automated.

### Restore and verify

1. Stop the optional poller and keep it disconnected while checking the copy. Run `make restore`, enter the archive path when prompted, then the passphrase. Invalid authentication, incompatible schema, integrity errors or an occupied destination stop the restore.
2. Recovery creates a new private `restored-*.sqlite` file. Private content stays encrypted under a fresh local key reference. The new format wraps the vault key inside the passphrase-protected archive. See [key handling](CORTEX.md#protect-an-existing-installation). No file is overwritten. Sessions and pairings are cleared, pending approvals and sends are cancelled, expired memories are filtered and interrupted local claims are released. Jobs start paused.
3. Stop the original app before running the exact `JARVIS_DB=… make start` command printed by the utility. Inspect Tasks, Activity and Memory. Check the last completed delivery and any reminders now overdue. Leave jobs paused while reconciling anything completed after the snapshot.
4. To return to the original, stop this process and run `make start` with your original database setting. If choosing the restored copy instead, keep its path in your private local configuration, re-pair devices as needed and resume only reviewed local tasks. Treat later external outcomes and local usage counters as unreconciled. Check the actual provider quota and Telegram history before separately opting back into live services.

Only the temporary Linux fixture has been verified. This procedure does not authorize a rollback of a production system or a restore over existing data.
