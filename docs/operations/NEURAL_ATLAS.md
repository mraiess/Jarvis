# Neural atlas, guided setup and local missions

This branch upgrades the existing checkout. It keeps the original sources of truth in SQLite. Use a synthetic profile for review. Before upgrading a populated profile, [back up on the old version](CORTEX.md#protect-an-existing-installation) and stop that version's API and worker. Keep the original vault key. Never run the previous binary against an upgraded database.

## Launch on Linux

From the repository root with the [desktop prerequisites](../../README.md#linux) installed, run the following.

```bash
make setup
make init
make desktop-build
make desktop
```

Skip `make init` for an existing configured checkout. The prepared app subsequently starts with `make desktop`. For a browser use `make run` and open [loopback](http://127.0.0.1:18743). A running desktop service already serves this address. Use the [Windows PowerShell sequence](../../README.md#windows) for a Windows checkout. The release shell uses the local API and the checkout's built web assets. It needs the checkout and Python environment.

## Private setup

![First launch with a synthetic owner](../design/screenshots/atlas-setup.png)

1. Authenticate as the local owner. Choose **Skip · Use offline** to use Cortex, reminders, missions and local commands without a cloud account. The selection survives sign-out and restart. In Settings choose **Manage integrations** to revisit it.
2. For optional text answers, use the owner's own [AI Studio key management page](https://aistudio.google.com/api-keys) privately. Confirm the project has billing disabled and check [model limits](https://ai.google.dev/gemini-api/docs/rate-limits) and [pricing](https://ai.google.dev/gemini-api/docs/pricing) on the intended project. If uncertain, stay offline. Never send a key in chat or put it in a frontend variable.
3. Select Gemini and paste the key in the password input on the trusted local client. Decline browser password saving. **Save key** writes immediately to a new private slot. The field clears and the visible suffix identifies the slot. The API never sends the key back. See [vault options](CORTEX.md#protect-an-existing-installation). The Linux default uses the account's private directory. Secret Service is opt-in before initializing the vault. Windows uses DPAPI. A process with the same unlocked account can still access local secrets.
4. Only if you authorize a live test, confirm the free project and click **Test connection**. This sends one fixed text prompt, “Reply only with JARVIS_OK”, to the listed model. It consumes a local reservation and may consume provider quota. Success checks the response for that key and model. It cannot establish eligibility or billing status. There is no paid fallback. If the reviewed model is unavailable, stay offline. A missing SDK requires `uv sync --frozen --extra gemini` in the checkout followed by a backend restart.
5. Only a successful model appears in **Verified model**. Configure requests per minute, requests per Pacific day and reserved tokens per minute. The local defaults are 1, 5 and 2048. The probe reserves 256 units. A question reserves its UTF-8 prompt bytes plus 288. Larger reported totals count toward the minute budget. A local refusal or provider cooldown leaves offline commands usable. Provider counters are unknown. Wait for budget availability before sending a question.
6. **Enter JARVIS** enables the exact-text preview path. Normal chat stays local. Each **Send once** requires a fresh preview and an unexpired 24-hour test. No automatic re-test. Replacement, removal, offline selection and starting a new test revoke previous preview grants. A saved key remains until removed. Cancel closes Settings without undoing an explicit key operation. Removal deletes the local slot. Revoke a compromised key separately with the issuer. Restores start offline without the wizard credential.

An older server configuration may have a separate CLI credential. Its existing diagnostic path is available until wizard enrollment or explicit offline selection. The wizard does not edit old environment files. The scheduler has no need for the key.

## Read the atlas

![Native Linux atlas with 96 synthetic records](../design/screenshots/linux-atlas.png)

- Choose **Cortex → 3D**. The seeded particle anatomy is decorative. Only colored rings are records. The shape is procedural and illustrative. The owner's reference ZIP informed the visual direction. Its demo records never enter the live graph.
- Drag or use arrows while focused on the canvas. Zoom with the wheel or + and −. Home resets. Select a neuron to center its region. Inspect type, project, source, revision and neighbors, then use Focus for its immediate neighborhood. The List offers keyboard selection and literal filtering. The 2D map remains available if WebGL 2 fails.
- Search and choose **Recall**. Numbered evidence and highlighted traversals come from the API. A supplied source is evidence of selection only. Unconfirmed suggestions remain in review. Particle movement never represents hidden model reasoning. The bounded event queue can omit bursts. The current graph and audit remain authoritative.
- Stop motion with Pause. Automatic orbit is opt-in and disabled under reduced motion. Rendering idles between changes and stops when the surface is hidden. Auto quality reduces particle density, resolution and background lines. Selected and traversed connections take priority. Use filters or List to disambiguate dense clusters.

![A real local recall over synthetic records](../design/screenshots/linux-atlas-recall.png)

## Speech

For real local microphone support stop the ordinary backend and run `make run-voice`. Open the browser or attach the prepared desktop with `make desktop`. Click **Local mic** to request permission. Say “system status”, “list tasks” or “help me”. Finish within ten seconds. Escape, lock, page exit, disconnection and Stop Jobs release capture. Amplitude follows incoming samples. No audio is stored by this workflow.

**Recall aloud** uses the text in the search box, retrieves local evidence and speaks up to 600 characters of the first match with a local English system voice. Speech start and boundary callbacks drive the meter. Some engines provide only a start callback. Use headphones for private text. **Synthetic demo** cycles through labeled states without using the microphone, provider, audio playback or invented memory events. Gemini Live, phone calls and Telegram calls remain gated.

## Execute a mission

![Local mission checked against fixture sources](../design/screenshots/atlas-mission.png)

1. Choose **Missions**. Enter a goal, choose an evidence brief, comparison or chronology, then select one to six current records. Comparison needs two. Search by project or title to narrow large lists. The rehearsal below is still editable and never runs tools.
2. **Review local plan** creates a versioned dependency graph. Review the selected sources and acceptance criteria. **Approve local run** authorizes only those revisions and read-only tools. Independent excerpts run with at most two worker threads. Synthesis ranks excerpts by goal words, compares shared vocabulary or orders creation dates. These deterministic tools cannot answer arbitrary research questions.
3. Each extraction earns one unit after a verbatim check, synthesis earns two and final validation earns one. Progress is verified units divided by planned units. Failed and active steps earn zero. A pending plan without totals uses an indeterminate indicator. Elapsed time is wall time since start, including pauses.
4. Pause invalidates outstanding leases. Resume explicitly. Stop Jobs leaves missions paused. Cancellation is terminal for the version. After worker loss, a 30-second lease can expire before retry. Transient errors get up to three attempts with backoff. Changed evidence, invalid output or retry exhaustion blocks progress. Review the audit and **Replan** with current evidence. The new version starts at zero and requires approval. A stale completed plan retains historical counts and hides the old result.
5. Results are reconstructed from current evidence and verified proofs. For an optional second opinion use **Review a one-time AI question** and select the minimum evidence. The server binds the exact goal, version, selected revisions and session to the preview. Workers have no cloud authority. No tools, external actions, attachments or complete vault are sent by this workflow.

## Offline visual demo and measurements

After installing web dependencies, generate a self-contained file with the shipping renderer. Open it locally. The benchmark additionally needs Chromium or a Playwright Chromium installation.

```bash
cd apps/web
node atlas-demo.mjs /tmp/Cortex-Atlas-Demo.html
node atlas-demo.mjs /tmp/Cortex-Atlas-Demo.html --measure
```

Synthetic fixture only. Chromium 159.0.8154.112, Linux headless ANGLE SwiftShader, 1000 × 647 CSS pixel canvas, automatic quality. Each run measured 48 requestAnimationFrame intervals after 32 warmup frames during orbit. Values include browser scheduling. Geometry setup is measured separately from the database, React, shader compilation and GPU upload. The graph has N−10 fixture edges and three steady-state draw calls.

| Nodes | Final tier | FPS | Mean ms | Median ms | p95 ms | Geometry setup ms |
|---:|---|---:|---:|---:|---:|---:|
| 100 | High | 38.4 | 26.0 | 33.3 | 33.4 | 3.3 |
| 400 | High | 34.7 | 28.8 | 33.3 | 33.4 | 12.4 |
| 2,500 | Medium | 35.6 | 28.1 | 33.3 | 33.4 | 57.1 |
| 10,000 | Low | 43.0 | 23.3 | 16.7 | 33.4 | 111.9 |

Quality varies with measured load, so the largest graph can render more frames with less background detail. Large rebuilds can still visibly interrupt interaction. These are single local samples on software graphics. Windows, the owner's RTX 3050 and end-to-end performance of a populated 10,000-record vault remain unverified.
