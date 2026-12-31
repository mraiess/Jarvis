# JARVIS visual system

## Direction: cinematic functional command center
Premium, dark, restrained, original visual identity. Inspired by a high-tech control room without recreating trademarked movie assets or generic neon UI. The interface should feel calm, compact, fast and intentional. Design for daily use, not a landing-page demo.

## Tokens (initial proposal)
- Background #0B1015, raised surface #111923, inset #0D151C, border #23313D.
- Primary cyan #56D9D1, muted cyan #2C7C80 (decorative only), foreground #E7EFF2, secondary #A6B4BE.
- Success #66D998, warning #F4C870, danger #F07880, neutral #788899.
- Typography: modern sans (Inter or system), monospace for time, identifiers and metrics. Use CSS variable tokens and test contrast; don't use dim cyan for essential text.
- Spacing base 4 px, common 8/12/16/24/32; radius 8–12 px; 1 px borders, minimal shadow. No excessive gradients/glass, emoji icon overload, or fake terminal decoration.
- Icons from cohesive open-source line icon system with labels. Charts sparse, accessible, verified values only.
- Reduced motion: smooth state transitions 120–200 ms; no continuous heavy effects. Orb uses CSS/SVG/canvas safely, actual live audio amplitude if available; static idle if unavailable. No constant CPU-heavy graphics.

## Desktop layout
Header: wordmark, local time, model/cloud state, system status, quick command shortcut and stop control.
Left sidebar ~220px (collapsible): Overview, Chat, Missions, Tasks, Memory, Devices, Integrations/Skills, Activity, Settings.
Main: centered chat/conversation panel with compact command bar, optional orb/voice state; alternate main panel for selected route.
Right rail ~320px (collapsible): mission progress, next reminders, activity and PC/VPS last verified health. Show empty/unconfigured state truthfully.
Mobile: single-column content, compact bottom nav and accessible menu; sticky composer, approvals and call controls reachable with thumb. Keep no horizontal scroll at 360px.

## Primary interaction
- Text composer and mic (disabled with reason if not configured); Enter send, Shift+Enter newline, keyboard focus.
- Chat messages show model, source and status; grouped tool activity, click to inspect safe details and evidence.
- Mission timeline: goal, steps, status, dependencies, pause/cancel and next action; display partial failure distinctly.
- Approvals: prominent concrete action, destination/effect; confirm/deny, expiry, no generic hidden approval.
- Voice screen: ring/connecting/live/ended states, mute, hangup, interruption; waveform from actual media and fallback icon. Do not fake a native call in unavailable state.
- Memory: clear user-editable fact cards, source/date, delete/export and privacy badge.
- Device cards: actual heartbeat/last-seen; unavailable is not zero usage. Quota display actual usage vs limit when available; stale indicator.

## Quality checklist
Lighthouse or equivalent local performance baseline; keyboard navigation, focus management, readable contrast, labels, reduced motion, long Darija/FR/EN content wraps, mobile 360/390px, tablet 768px, desktop 1440px. Show loading, empty, error, offline, over-quota, permission denied and success states. No fake data except explicitly tagged demo mode. Check layouts through browser before calling UI complete.
