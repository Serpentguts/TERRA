# P0a.1 | Acceptance and review criteria

[Founder roadmap](FIELD-ALPHA-P0A-1-ROADMAP.md) · [Existing P0a tests](../field_alpha/acceptance.cjs) · [Pilot gates](SPRINT-02-3-5-PILOT.md)

**Status — specified, not executed.** These are proposed future tests, separate from the 60 evidence specifications. Implement them alongside the corresponding approved functionality. Keep the P0a independent review on its existing candidate. Record the approved integrated SHA, corrective review, migration evidence and explicit implementation authorization before starting.

Use isolated synthetic profiles, frozen clocks, fixed identifiers, controlled transaction barriers and generated media. Never issue real provider requests. Keep two authored test releases R1 and R2. Include two unrelated concepts called “Moon cap”, an accented alias, a synonym, variable-depth parents, a genus-only record and an unranked concept. Use fictional labels, not scientific claims. R2 renames one accepted label and retires another. Include malformed variants. Keep the actual licensed source and its manifest separate from these test fixtures.

## Taxonomy and observation history

| ID | Action | Required observable result |
|---|---|---|
| T01 | Remove authorization, version, attribution or checksum, then corrupt bytes or introduce duplicate IDs, dangling aliases and lineage cycles. | Each invalid release fails closed before activation. Prior valid search and history remain usable. Without a valid release offer unknown and manual proposal only. Show attribution for the valid release offline. |
| T02 | Query scientific name, common name, synonym, accented and unaccented variants, mixed case and extra spaces offline. Repeat after reload with identical input. | Stable ordering, one row per concept, original display spelling, matched alias, accepted name, rank, lineage and release. A synonym preserves both matched and accepted text. No external request. |
| T03 | Type the shared common name, then a partial name and a nonmatch. Clear and cancel. | Show both homonyms with distinguishing parent context, no silent match, no new event from navigation. A nonmatch allows unknown and manual tentative entry. |
| T04 | Use keyboard alone, then touch. Open the labeled combobox, navigate options, select, cancel and clear. | Accessible expanded state, listbox, active option and result count. Arrows move, Enter previews, Escape closes without saving, Tab leaves normally. Touch selection survives focus changes. Explicit save alone records a proposal. |
| T05 | Save unknown, propose A, revise to B, return to unknown, then reselect A. Reopen. | One observation, five ordered states, earlier aliases, reasons and sources intact. Active label matches the last event. No validation, points, privacy change or evidence mutation. |
| T06 | Upgrade a legacy P0a copy with current B and newest-first history A, unknown, A. Interrupt conversion and retry. | Oldest-first rendering A, unknown, A, B exactly once. Unknown dates remain unknown. No invented source, duplication, overwritten note or changed ID. Aborted conversion leaves the original readable. |
| T07 | Activate R2 while viewing an R1 proposal, then revisit retired and renamed names. | Historical label, hierarchy and release unchanged. A replacement requires a deliberate new event. No network fallback or reassignment by matching text. |
| T08 | Race two edits at one revision in both orders. Abort an event write and lose a successful response. Retry and try the same key with changed intent. | One winner, stale editor retains input and must resolve. No half-updated pointer, no duplicate event on identical retry and no conflicting reuse. Confirmation follows durable local commit. |
| T09 | Add synthetic concepts for fungi, plants, insects, birds, reptiles, amphibians, mammals, other invertebrates and microscopic examples across lineages. Add an unfamiliar group, missing rank and optional measurement. | All round-trip through the same API-independent local record shape. Scale does not force rank. Missing group or species never blocks a note-only save. |

## Personal identity, privacy and presentation

| ID | Action | Required observable result |
|---|---|---|
| P01 | Open a new profile, edit generated avatar, cover, fictional biography and interests. Cancel, then save and reload. | Default private state, cancel is inert, only confirmed changes persist. No arbitrary files, URL-based images, markup execution, contact lookup or account linkage. |
| P02 | Toggle each optional section and pin visibility, then reopen via deep link and Back. | Only explicitly included material appears. No public audience option. Hiding profile content leaves Journal records intact. Private status and unlocked-device limitation remain visible. |
| P03 | Add photo and note-only fixtures plus a draft. Browse gallery, pin, reorder, unpin and follow links. | Stable record IDs, no evidence copies, no duplicate pins and no draft in the gallery. Full Journal still contains all records and Resume. |
| P04 | Remove or restrict a referenced fixture in a second tab during delayed gallery rendering. Switch to another isolated context. | Stale rendering cannot reveal the thumbnail, label or placeholder identity. The second profile sees none of the first profile. No write to ordinary TERRA stores. No claim of a production account boundary. |
| P05 | Feature and remove a cosmetic item. Replay a completion and change the proposed taxon. | No extra award, altered validation, journal mutation, rarity or exact-location benefit. Existing earned artifacts survive the upgrade. |
| L01 | Apply each approved static theme at 320 CSS pixels, landscape and 200% text. Test long labels, empty states, keyboard and touch. | No horizontal clipping or covered content. Decorations are ignored by assistive technology and pointer events. Visible focus, readable contrast, at least 44 by 44 CSS pixel primary targets. |
| L02 | Enable reduced motion before load, toggle it at runtime, hide the page and leave Profile. | Static baseline has no animation loop. Any later companion must stop immediately on reduced motion, Off or backgrounding. No companion code or downloads required for this increment. |

## Groups, navigation and learning

| ID | Action | Required observable result |
|---|---|---|
| G01 | Open each of the five proposed disciplines offline and add one more generated discipline through the same content structure. | All cards display topic, example, accessible description, prompt and rationale. No real names, participant claims or private gallery items. |
| G02 | Answer differently, skip, repeat and reopen the existing fern exercise through the old Community link. | Explanations encourage another look. Prior lesson completion persists. Repeated attempts yield no duplicate item. No message, evidence attachment, membership, publication or queued send. |
| G03 | Insert an unmistakable synthetic private sentinel into the journal and profile. Inspect teaching cards, page history, requests and feedback UI after reconnect. | No sentinel in Groups, outgoing traffic or feedback. No fake online activity, member counts or upload controls. |
| N01 | Traverse all five destinations at 320, 390, 430 and 768 CSS pixels plus landscape. Repeat with keyboard. | Capture stays central and one activation away. Labels remain readable, selected page is announced, focus is predictable and overlays close without losing draft text. |
| N02 | From Explore and Profile open Journal, resume a draft, review an old entry, correct its identification and go Back. Exercise #journal, #entry and legacy Community links with valid and missing IDs. | Journal is a visible single activation from each entry point. Preserve real P0a #entry-ID links and draft state. Safe fallback for absent IDs. No live social or provider route. |
| N03 | Compare original and proposed navigation with identical generated tasks in both orders. Record taps, wrong turns, help and completion manually. | From every destination Journal takes at most two activations. Require both one-tap shortcuts, no loss of access or drafts and no critical accessibility regression. If retrieval deteriorates retain the original layout and reassess. |

Proposed debrief for a future approved review with synthetic tasks only. Ask “What did you expect when selecting a name?”, “How would you find yesterday's notebook entry?”, “Who can see a pinned discovery?” and “What would you like to investigate next?” Record task counts, omitted answers and design decisions without names, content, query history, screenshots of private data or passive telemetry. No participant contact is authorized.

## Cross-cutting release gates

| ID | Evidence required for a future candidate |
|---|---|
| S01 | Run original P0a scenarios on the unchanged P0a reference and equivalent assertions on the candidate. Preserve all seven groups including lost-write recovery, stale-tab denial and keyboard navigation. Where navigation changes, document old and new selectors and compare behavior. Never remove an assertion to pass a test. |
| S02 | Allowlist only reviewed static local files. Block and log unexpected requests before dispatch in tests. Probe search typing, pasted markup, images, deep links, delayed callbacks, offline reconnect and old tokens. Require zero external traffic, no typed data in URLs, diagnostics or analytics and denial of identification, camera, GPS, weather, map, publishing, inference, social and blockchain paths. |
| S03 | Test initial load then offline interaction, cold restart separately, quota denial, aborted writes, storage clearing in disposable fixtures, missing dataset and rollback. No false saved status or automatic transfer. Keep cold offline launch and complete photo backup unverified until independently demonstrated. |
| S04 | On the exact future candidate require at least 350 Python including five live PostGIS and zero ResourceWarnings, 94 JavaScript, 23 uninterrupted Chromium scripts including 28 integrity checks, plus all P0a and new P0a.1 checks. Repeat empty and populated upgrades, clean drift and preservation of 17 seeded tables and 8,500 spatial reference records. Record versions, SHA, failures, retries and omissions. |
| S05 | Preserve the [evidence register](SPRINT-02-3-4-C-CONTINUITY.md) at 25 model-level, 31 partial, 4 deferred. No advancement by UI work. Keep [02.3.4 D and original 02.3.5 obligations](SPRINT-02-3-5-CLOSURE.md), LOW-01, provisional limits and retention, bounded replacement, shared-device isolation and all inherited production gates open. |
| S06 | Obtain independent review of source permissions, accessibility, data compatibility, privacy and test results. Provide five mobile screenshots plus search, history and private profile states. No launch, social access, evidence sharing, deployment or real media approval is implied. |

**Stop conditions.** Missing source rights, widened visibility, external disclosure, lost data, forced identification, blocked journal access or weakened regression expectations block advancement. A positive engagement signal cannot offset any of them.
