# UX/UI — command center

## Identity
Dark cinematic command center, restrained cyan/teal accents, subtle grid/noise, sharp typography, readable contrast. Avoid constant glowing animations, fake terminal output or excessive sci-fi ornamentation. Design desktop and mobile; reduce-motion support. User values clean, polished interfaces.

## Screens
- **Home:** greeting and local time; AI status, PC/VPS connectivity, active missions, upcoming reminders, quota, quick command box.
- **Chat:** streaming assistant responses, file/voice input, model/cloud badge, citations and tool activity cards. “Thinking”, “Waiting for approval”, “Unavailable”, “Verified” states; no fabricated activity.
- **Missions:** ordered steps, progress, timestamps, evidence, partial/failure/blocked state, pause/resume/cancel.
- **Tasks:** Today/upcoming/recurring, calendar view, timezone editor, reminder channel, quiet hours.
- **Voice:** clear call direction/ringing/connected state, mic/speaker/mute indicators, waveform from actual audio, interrupt/hangup. Native Telegram call status when adapter connected; voice notes fallback labeled.
- **Memory:** list facts/preferences/projects with source and timestamp; search, edit, forget, export, privacy filter.
- **Devices:** online/offline and last seen; approved capabilities, pairing/revoke, read-only health, per-device actions.
- **Skills/Integrations:** connected/disconnected scope, permissions, readiness, install/disable, quota/errors.
- **Activity & approvals:** approval cards show exact action, target, effect, expiry, allow/deny, verified result. “Stop all” always discoverable.
- **Settings:** language (Darija/French/English), voice, mute/quiet hours, privacy/cloud preferences, model routing, cost limits and backups.

## Interaction rules
- Clear status updates, keyboard navigation, focus rings, accessible color contrast, touch targets, text labels alongside icons, no essential information solely by color.
- Confirmation only where risk requires; default read-only and reversible actions show audit/undo. Sensitive action preview cannot be replaced by a generic yes.
- Show last-verified timestamp and distinguish stale/offline results.
- Never render untrusted model or retrieved HTML without escaping/sanitization.
- Empty states give specific next step (pair device, connect Telegram, test model), no placeholder as live stats.
- Responsive navigation; desktop sidebar, mobile bottom navigation. Responsive voice screen and action cards. Error recovery with safe retry only.
- V1 use system theme fallback; no heavy video backgrounds, no dependencies solely for decoration. Performance budgets verified later.
