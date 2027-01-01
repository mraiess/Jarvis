# JARVIS feature ideas

**For review · 24 proposals · No implementation selected**

My first pick is **01 Quick capture → 02 Desktop reminders → 03 Catch-up**. Together they solve a complete problem. You can make a promise to yourself while working, get reminded at the right time and recover it if you were away. All three can work locally without a model account.

If you want JARVIS to feel more personal, start with **09 Project handoff**. If conversation matters most, start with **17 Private cloud preview** and **18 Natural chat**.

## What would change in daily use?

Imagine you’re debugging a project when you remember a client follow-up.

> **You** · Remind me tomorrow at 9 to send the revised estimate.
>
> **JARVIS** · Tuesday, 09:00 · Africa/Casablanca · Remind on this computer
>
> **Choices** · Save · Change time · Cancel

You save it and go straight back to the editor. The next morning, your laptop is asleep at 09:00. When you open it at 09:40, JARVIS shows one catch-up item.

> **Missed at 09:00** · Send the revised estimate
>
> **Choices** · Mark done · Snooze 20 min · Open project

The important distinction is between a reminder firing and the work actually getting done. The assistant should track those separately. Sending the estimate would require its own approval.

## Choose a direction

| If you want… | Start with | Main tradeoff |
|---|---|---|
| Fewer interruptions while working | 01, 02, 03 | Notifications depend on the desktop session. A sleeping PC cannot alert you on time. |
| An app you can open like any other desktop tool | 04, 05, 06 | Packaging and background behavior need separate Linux and Windows checks. |
| An assistant that remembers each project | 09, 10, 11 | You need a quick way to correct stale or misplaced facts. |
| A study and freelance companion | 12, 13, 14 | The first version depends on notes and opportunities you supply. |
| Natural multilingual conversation | 15, 17, 18 | Local date handling is useful immediately. Cloud reasoning adds privacy and quota decisions. |
| Help while the laptop is off | 21, 22, 23 | Requires authorized messaging, hosting and reliable synchronization. |

## Ideas to review

**Size** describes the smallest useful version. **S** uses an existing workflow, **M** adds a workflow or stored state, and **L** crosses platform, provider or deployment boundaries. These are relative estimates.

### Desktop and attention

| ID | Feature | First useful version | Size |
|---|---|---|---|
| 01 | **Quick capture from any app** | Use a configurable shortcut to open a one-line window over the editor. Save a reminder or draft a note. Escape returns focus to the previous app. Never read the clipboard automatically. | M |
| 02 | **Desktop reminders** | Show a private notification with Done, Snooze and Open. Hide the title by default on a locked screen. Keep an in-app inbox when notifications are unavailable. | M |
| 03 | **Catch-up after sleep** | Group overdue items into one summary. Let me reschedule two and dismiss a third. Preserve recurring schedules and avoid replaying old alerts. | M |
| 04 | **One-click startup** | Launch the local API and worker with the desktop app, or reconnect to an existing trusted instance. Never start a second scheduler. Show what stays running on exit. | L |
| 05 | **Start with my computer** | Offer an explicit startup preference with a visible tray icon, a disable switch and a clear distinction between closing the window and stopping the service. | M |
| 06 | **Private presentation mode** | One shortcut hides chat, memory, task titles and notification previews before screen sharing. Keep Stop jobs available and require unlock to reveal private content again. | M |
| 07 | **Focus session** | Pick one task and a duration. Defer routine alerts, show time remaining in the tray and ask what changed at the end. A focus session should never cancel pending approvals. | M |
| 08 | **Why didn’t I get reminded?** | Open one reminder to see its time zone, worker state, pause history, attempted delivery and last confirmed result. Mark missing evidence as unknown. | S |

### Projects, study and freelance work

| ID | Feature | First useful version | Size |
|---|---|---|---|
| 09 | **Project handoff** | End a session with three short lines about what changed, what is blocked and what to do next. “Where was I?” reopens the last handoff with its date and linked tasks. | M |
| 10 | **Project-specific memory** | Keep course notes, client preferences and coding decisions separate. Preview which facts will follow you when switching projects. Promote a fact to global memory explicitly. | M |
| 11 | **Memory corrections** | When a new deadline conflicts with a saved one, show both sources. Choose Replace, Keep both or Ask later. Show affected reminders before changing any dates. | M |
| 12 | **Study from my mistakes** | Turn selected notes into question-and-answer cards. After each session, resurface missed questions first and link back to the passage that supports the answer. | M |
| 13 | **Freelance follow-up list** | Paste a lead, record the next step and track the last contact date. Show unanswered leads after a chosen interval. Keep all replies as drafts. | M |
| 14 | **Estimate versus actual** | Track time on a selected project with a manual timer. Compare the original estimate with logged sessions and use the difference when planning the next job. | M |
| 15 | **Darija, French and English date preview** | Understand a short set of mixed-language requests such as “Fekkerni demain à 9h”. Show the exact day, time and zone. Ask when “next Friday” or “at 9” is ambiguous. | M |
| 16 | **What fits in 20 minutes?** | Give tasks a rough duration and energy level. Suggest up to three that fit the time available, with a short reason for each. Never move deadlines automatically. | S |

### Conversation, voice and connected services

| ID | Feature | First useful version | Size |
|---|---|---|---|
| 17 | **Preview what gets shared** | Before a cloud request, show the exact selected text, facts and attachments that would leave the computer. Remove individual items or stay local. Start with a mock preview that sends nothing. | M |
| 18 | **Natural chat with verifiable answers** | Enable a configured provider after the approved free-tier check. Link factual answers to authorized records. If quota runs out, keep local commands available and show the reason. | L |
| 19 | **Hold to talk** | Hold a key to speak, release to submit and press Escape to discard. Let the orb follow microphone level. Start with the three supported English queries and label them clearly. | M |
| 20 | **Searchable conversations** | Split conversations into named threads. Search locally by phrase, project or date. Pin important answers and preview what deleting a thread would leave in saved memory. | M |
| 21 | **Phone reminders with acknowledgements** | Opt in to a specific Telegram reminder. Snoozing it on the phone updates the desktop. Reject duplicate or expired button presses and flag uncertain sends for review. | L |
| 22 | **Always-available scheduler** | Move scheduling to one approved private server. The desktop shows which host owns delivery and when it last synchronized. Avoid scheduling the same occurrence on two machines. | L |
| 23 | **Morning brief with sources** | Start with local deadlines and unfinished follow-ups. Add authorized calendar or repository changes later. Label disconnected sources and offer one optional phone summary during chosen hours. | M |
| 24 | **Mission rehearsal** | Ask “Help me prepare a client demo.” Preview the proposed steps, required permissions and possible side effects. Edit or skip steps before starting. The first version only produces a plan. | M |

## How I’d judge the first three

| Proposal | A convincing demo | Failure to prevent |
|---|---|---|
| 01 | Capture a reminder from the editor, return to the same cursor position, then find the reminder in Tasks. | An offline save claims success or pressing Enter twice creates duplicates. |
| 02 | Snooze once, restart JARVIS, and receive one alert at the new time. | Closing a notification marks the work complete or exposes private text. |
| 03 | Resume after three missed reminders, see one summary and reschedule one item. | Reopening the app repeats the summary or changes the rest of a recurring series. |

**Order matters.** For an installed app that works without a terminal, move **04** ahead of **01**. For dependable phone alerts while the computer is off, **21** needs an always-running backend such as **22**. The local version of **23** can work independently.

## What already exists and what needs permission

The [current prototype](README.md) already has a tray, a shortcut to raise the window, a command palette, local reminders, editable memory, approvals, a voice orb and read-only Linux health reports. The desktop currently needs a separately running backend. Chat uses local commands. The microphone accepts three optional English queries. See the [verification log](docs/planning/PROGRESS.md) for what was exercised.

- **Desktop and local data** build on J-004 through J-009. Keep the existing browser workflow and test shortcuts, startup and notifications on each target OS.
- **Cloud and Telegram** extend J-010 through J-016. Live requests, delivery and calls need separate owner-authorized checks. No paid fallback. Hold-to-talk does not require always-on listening.
- **Connected sources and missions** relate to J-017 through J-023. Reading a selected source grants no authority to send, publish, run commands or control a device. Preserve exact approvals and Stop jobs.
- **Later experiments** include the local model, wake word and specialist skills in J-024 through J-026. I’d first measure which daily tasks the simpler features still cannot handle.

These numbers are review shortcuts. The [backlog](docs/planning/BACKLOG.md) and [roadmap](docs/planning/ROADMAP.md) remain unchanged.

## Your review

Pick any IDs, mix groups or reject a direction. An example reply would be **“Build 04 first, then 01 and 02. Keep everything local. Leave 18 and 22 for later.”**
