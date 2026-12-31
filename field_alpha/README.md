# TERRA Field Alpha P0a.1 | Synthetic local review

[Current implementation, founder walkthrough and acceptance map](P0A1.md). Historical P0a review instructions below use the new isolated port.

Implementation based on planning commit 8079c93 and its parent 0418ae3 above v0.2.0-evidence.5. [Product plan](../docs/SPRINT-02-3-5-FIELD-ALPHA.md) · [Open obligations](../docs/SPRINT-02-3-5-CLOSURE.md) · [Release checklist](../docs/SPRINT-02-3-5-PILOT.md)

## Review on Windows

From the repository root run `python field_alpha/serve.py`. Open http://127.0.0.1:8236/ in a dedicated disposable browser profile. Keep the server local. Stop with Ctrl+C. Do not serve the checkout as a directory or point this build at the ordinary journal origin. No installation, Flask, provider, database or account is needed to open the notebook. No real data, photos, personal details or locations.

1. Open Privacy and help. Explore offers a field question and quick links. Use the central Capture action to select a generated scene or note only. Write fictional features and wait for the draft confirmation.
2. With the page open, switch DevTools Network to Offline. Move between screens, resume the draft, save it privately and check its detail. Enter a tentative name or leave unknown. Review the previous labels after revising. Go back online before reloading. Use the same browser profile and exact origin to reopen the journal.
3. Try the fern question in Community. Either answer completes practice. Review the moss bed, dew drop and fern in Terrarium. These are fixed, non-transferable visual milestones derived from one and two saved examples and completing the lesson. The two-example threshold makes the prototype testable in one sitting instead of waiting a day. No points, monetary value, streaks, rarity weighting, peer endorsement, science decisions or reward ledger writes.
4. Report difficulties verbally using the prompt in Help. No automatic telemetry or feedback submission. Do not invite participants.

## Isolation and design

- Dedicated loopback origin and explicit path list. Only the shell, stylesheet, alpha, guide, fixture and portfolio scripts, generated three-panel image and existing terra-life facts script (terrarium-life.js) are served. No API, Flask route, directory listing, remote fonts, camera, photo picker, worker, user-provided image URL, agent, location lookup, weather, tiles, publication or analytics. Browser policy denies connections, framing, form submission, workers and location/camera/microphone access. No browser storage key, token or journal import from the main app. A different origin isolates storage, not access by another person with the same browser profile.
- Reuses the five-position bottom bar and central action pattern, journal-to-detail workflow, naturalist prompt concept, living jar motif and TerraLife fern fact. Independent presentation avoids loading legacy scripts with local persistence or network side effects. The new jar is a static inline illustration. The only photographic material is an AI-generated practice sheet in woodland.png. Teaching examples and tentative IDs are not scientific references.
- One IndexedDB record in terra-field-alpha-p0a stores a single resumable draft, observations, prior tentative labels and practice completion. Only the fixture index is retained for an image. A read/write transaction compares the saved revision before replacing the record. Approval appends the observation and clears the draft together. Same-tab edits serialize. A stale writer stops with the text visible for manual copying. A failed write shows a retry action. Concurrent merge resolution and multi-draft management are outside P0a.
- The entire notebook is rewritten on each save. Intended for a small synthetic session only. No server backup, photo-inclusive backup, encryption guarantee, application lock, recovery from profile deletion or cross-device synchronization. Only successfully committed drafts survive closing. Single-tab offline interaction after loading was exercised. No service worker or verified cold offline start. The local server is required for a fresh load. Do not use as evidence custody.

## Permanent checks

With the server running, in a second PowerShell window using the existing Playwright installation run

```powershell
$env:NODE_PATH = "$env:USERPROFILE\TERRA\node_modules"
node field_alpha/acceptance.cjs
node field_alpha/discovery.cjs
```

Set P0A_SHOTS to an existing output directory to save five 390 × 844 screenshots. The script uses fresh synthetic browser contexts. The separate command leaves the existing 23-script workflow unchanged. Run it in addition to the main suite. The workflow now requires both suites. Fresh hosted results require separate publication approval.

Local verification passed seven grouped checks including keyboard focus, dialog escape, 320/390/430/768 CSS pixel widths, 44-pixel navigation targets, offline practice, tentative labels, reload, fresh profile, stale tabs, interrupted storage and journal approval. The test intercepts requests and aborts unexpected destinations, checks CSP blocks attempted fetches before dispatch, and independently verifies the loopback server rejects non-allowlisted routes. Legacy deep links do not activate other screens. It checks a simulated transaction abort, not physical disk exhaustion. Physical phones, camera, accessibility services, adversarial device isolation, prolonged offline operation and participant usability were not verified.

The unchanged main application passed local Python discovery 350/350 including five live PostGIS with zero ResourceWarnings, JavaScript 94/94, Chromium 23/23 without retries including 28 integrity cases. Disposable empty and seeded upgrades ran twice each with clean schema drift and preserved 17 populated tables including 8,500 spatial references. The separate alpha checks were rerun after final UI and interrupted-write test changes. This increment adds no migrations.

## Still blocked

P0b reliability, FA01 cold start, real format handling, full FA03 conflict recovery, FA05 privacy and lock checks, FA08 protected restore and exit, physical-device and accessibility review, security and independent review must precede participant use. FA07 remains separately gated. Sprint 02.3.4 D isolated disaster rehearsal, original 02.3.5 full synthetic integration, compatibility, E09/E32 shared-device protections, E17/E19 disabled-path checks and independent corrective review remain mandatory. Retain the 25 model / 31 partial / 4 deferred register, LOW-01, provisional processing and retention including 90-day receipts, bounded replacement, all inherited privacy and production restrictions. No new acceptance promotion. No production access or real evidence sharing is authorized.

## P0a corrective verification

The same acceptance command now runs the seven original groups followed by six corrective groups in corrective.cjs. Use the server from the worktree being tested. The keyboard check waits for Capture to render before testing main focus. No timeout increase.

- MEDIUM-01. Try /?review=1 and /?utm_source=founder#capture on the loopback origin. Only the path before the first question mark selects a permitted file. Queries are ignored, never used as notebook content. Do not put sensitive data in a URL. Host checks, response policies and denial of unsupported paths remain in force.
- LOW-02. The Community retry notice remains visible while retrying. Navigation stays available while conflicting writes are disabled. Completion renders the current destination and only writes lesson feedback on Community. Tests cover staying, leaving and browser Back after an aborted lesson.
- LOW-03. Clearing all text from a note-only draft clears its empty placeholder through the ordinary revision check. A selected scene counts as content. Old blank placeholders are ignored on open without a storage rewrite. Use Discard draft and confirm to remove a populated draft. Cancel retains it. An aborted transaction permits retry, and a conflict requires a reload after copying any unsaved edits.

This is local synthetic coverage only. The release and recovery restrictions above still apply.
