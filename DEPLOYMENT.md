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
