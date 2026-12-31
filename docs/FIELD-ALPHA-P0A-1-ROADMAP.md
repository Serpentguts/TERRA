# Field Alpha P0a.1 | Scientific Discovery and Naturalist Identity

**Founder feedback and proposed roadmap. Documentation only.** Recorded against the [P0a prototype](../field_alpha/README.md) at `e6c2d8fb52ff1f28abcae00977a11e42368d4ed0`. This proposal amends the [Field Alpha plan](SPRINT-02-3-5-FIELD-ALPHA.md) for the next approval decision. It does not change the candidate under review. See [acceptance and review criteria](FIELD-ALPHA-P0A-1-ACCEPTANCE.md).

## What the founder wants to learn

Can a naturalist find the right name without a connection, document uncertainty, and recognize their own work when returning to TERRA? Can a group teach someone something useful without needing a social account?

These are founder priorities, not findings from a participant study. No participant sessions or measured improvements are claimed. Proposed defaults below remain subject to approval.

| Founder direction | Product commitment | Evidence to request |
|---|---|---|
| Utility | Make offline name search and durable identification history the first implementation slice. Keep Capture fast and naming optional. | Find a synonym, distinguish two ambiguous names and correct a proposed ID without losing a note. |
| Engagement | Make Profile a recognizably personal field collection. Retain the jar and offer discipline-specific questions. | Return to a favorite find and explain one new feature learned. |
| Trust | Private by default. Separate a typed guess, a name match and an independent scientific decision. | Predict the audience, remove a pin and trace a correction back to its source. |
| Feedback | Keep the existing Help prompt local. Ask about the experience of finding a name, journal or discipline. | Record the exact task, point of hesitation and suggested change in a voluntary facilitator debrief. Never send typed queries or observations. |

## Dependency order and decision gates

1. **Protect P0a.** Keep its independent technical review separate on the exact reviewed SHA. Complete corrective work and independent re-review if required. A passing implementation test log alone is insufficient. A blocking finding takes precedence over this roadmap.
2. **Integrate only under separate authority.** Record the review decision, approved publication and integration references, tested checkout and tree, regression and migration evidence, branch preservation, merge parents and fresh post-merge checks. Stop on a changed reference or failed mandatory check. No publication, merge or tag authorization follows from this document.
3. **Request specific P0a.1 implementation approval** against the verified integrated parent. Compare any P0a corrections with this plan before branching. Do not use this documentation branch as a shortcut past integration. Until then, no new application code, dataset acquisition, generated profile assets or executable tests.
4. **First build after approval.** Sequence A through D below. Use a synthetic, isolated browser profile and existing dependencies. Each slice must preserve the earlier tests. Review the combined change independently before any later publication. No real user onboarding.

| Order | Deliverable | Exit before advancing |
|---|---|---|
| A | Taxonomy source decision, deterministic offline search, explicit save, corrections and history | T01–T09 and S01–S04. Stop if local redistribution rights or data lineage cannot be shown. |
| B | Private naturalist profile, gallery, favorites, artifact shelf and complete journal links | P01–P05. Verify private utility before decorative motion. |
| C | Local teaching directory, reuse the Community lesson, compare navigation options | G01–G03 and N01–N03. Retain the existing navigation if retrieval or recovery regresses. |
| D | Optional static styling, accessibility, regression, independent review and release decision | L01–L02 and S01–S06. Animation is optional and requires a separate performance and accessibility decision. |

## A. Name a discovery, then change your mind

From Capture or a saved observation, tap **Propose a name**. Search the on-device index with keyboard or touch. Each row shows the matching name, scientific name, rank and enough parent context to distinguish look-alikes. A synonym shows “Also known as …” and the source's accepted name. Selecting a row opens a preview with hierarchy and source version. Only **Save tentative ID** changes the record. “Accepted name” describes the checklist's naming convention, never identification accuracy. Never label the observation verified. Cancel leaves the previous entry intact.

Keep **Unknown** visible even when search is empty, unavailable or ambiguous. Preserve free-text tentative labels for gaps. Offer a less specific taxon when supported. A missing match says “Not in this local guide” and never implies absence in nature. No online fallback. A photo, name or suggestion never triggers inference, publication, scientific review or a reward.

**Local source contract.** No source has been selected, licensed or imported in this planning increment. Start with a small curated, authorized local checklist for fungi, plants and insects. Before distribution record title, maintainer, edition, retrieval date and URL, rights holder, exact license or written authorization and redistribution scope, attribution text, transformation and filtering steps, geographic and language limitations, counts, file checksum and internal release ID. Include attribution offline. Check name, image and narrative rights independently. Do not repurpose the application's online species lookup as a dataset. Use clearly invented fixtures for deterministic tests. Never ship invented relationships as reference taxonomy.

**Portable record design.**

- Use a stable internal concept identifier with explicit source namespace, source taxon identifier and release. Store accepted scientific name, optional authority, rank, parent reference, localized common names and typed synonym relationships. Allow multiple candidates per name. Validate missing targets, duplicate keys, unresolved chains and parent cycles before activation. Separate search aliases from accepted concepts. Preserve Unicode spelling in display.
- A search index can normalize case, whitespace and diacritics for lookup. Order exact before prefix before broader matches. Within a match tier prefer accepted scientific, common then synonym matches, followed by stable scientific name and qualified identifier. Deduplicate aliases of one concept only. Show homonyms separately. Bound visible results and expose more matches without silently selecting the first. No fuzzy auto-correction or query telemetry.
- Groups are optional facets over concepts, not an exhaustive enumeration. Traverse variable-depth lineage and support unranked, missing or disputed classifications. Allow birds, reptiles, amphibians, mammals, other invertebrates, microscopic organisms and unfamiliar future groups without a schema change. “Microscopic” can describe scale across many lineages. A focus group is a learning interest, never a taxonomic rank. An observation can remain unclassified. Keep optional scale, method, measurement, unit, uncertainty and provenance extensions separate from names and media.
- Preserve the observation ID, evidence references and ordering, privacy and field notes independently of naming. Append a local identification event with event ID, observation ID, expected revision, sequence, time when known, prior event, source of proposal, status, optional rationale, selected concept and source release where available, and the displayed name, matched alias and lineage snapshot. Unknown clears the active proposal through a new event. Never mutate an earlier event to reflect a newer checklist.
- P0a uses current `name` and newest-first `history` strings. Preserve every occurrence and empty unknown label in original order, including repeated names. Render legacy values as unattributed proposals with unavailable dates and source when unknown. No inferred identity or silent relabeling. Store the event and active pointer in one revision-checked transaction. Reject stale writes, preserve competing text, retry the same intent once logically and show a recoverable error on interruption. A new checklist version may offer a review prompt, never an automatic change. Invalid updates leave the last valid index and all observations readable.

## B. Profile as a private field collection

Proposed first viewport from top to bottom:

1. A wide generated habitat cover, overlapping illustrated avatar and **Private · this browser** status. Use an explicit Edit button, fictional display name, short biography and selectable interests. All inputs are synthetic exercises. No real photo picker or contact fields.
2. A persistent **Open Field Journal** action with saved and draft counts, visible before scrolling. A compact gallery uses the existing practice scenes. Each tile opens the canonical journal detail. Text-only observations have an accessible note tile. Include an empty state leading to Capture.
3. A curated **Pinned discoveries** row and **Featured artifacts** shelf. Pin, reorder and unpin by stable reference. Do not duplicate evidence, retain restricted thumbnails or write into the scientific record. Handle missing references with a neutral empty slot. Keep a clear route to every observation and unfinished draft even when hidden from Profile.
4. A private editing preview and explicit **Show on my private profile / Hide from profile** controls for biography, interests, finds and artifacts. Initialize optional sections hidden until deliberately enabled. Audience stays **Only me on this browser**. Explain that another person using this unlocked browser profile can see local material. No public toggle, share URL, social handle discovery, follower count or inferred server identity. Changing visibility must never widen observation privacy.

## C. Groups and the navigation experiment

| Destination | Proposed responsibility | Existing work to keep |
|---|---|---|
| Explore | Field prompt, one-tap Journal, Resume draft, recent finds and a lesson | Existing generated woodland hero, journal preview and feedback entry |
| Groups | Browse local study cards by discipline | Existing Community card, fern lesson and TerraLife facts with prior completion preserved |
| Capture | Prominent center control for synthetic scenes or notes, optional naming | Autosave, interrupted approval recovery, revision checks and visible privacy |
| Terrarium | Living collection and reasons for each ornament | Existing jar artwork and cosmetic milestones |
| Profile | Personal identity, favorites and full private Journal entry | Current journal detail, label history, vegetation palette and card language |

Compare this with the existing Explore / Field Journal / Capture / Terrarium / Community order. Moving Journal out of the bar frees space for identity but costs a tap from some screens. Keep the Journal route, entry links, scroll return and browser Back. Preserve the old Community link as a local alias to Groups. Do not redirect legacy hashes to live services. Test both layouts against identical tasks before settling the order. Do not ship two competing navigation systems.

**Directory prototype.** A local card carries a discipline ID, generated example, accessible description, field question, explanation and optional next exercise. Never populate it from private observations. Include Mycology (compare cap undersides), Botany (unfurling fern), Entomology (describe beetle markings), Restoration (compare ground cover in two fictional plots) and an expandable example such as Freshwater Ecology (notice microhabitats). Use accurate reviewed prompts, mark synthetic illustrations clearly and avoid asserting a species from appearance alone. Open, practice, skip and revisit are sufficient. No joins, member directory, online counts, messages, feeds, contacts, rankings, notifications or remote requests.

## D. Living identity without competition

Start with a choice of woodland, meadow or wetland color and texture presets, quiet moss edges and vines confined to the cover margin. Keep names and controls on solid readable surfaces. A later optional insect companion can perch in an unused header corner. Default to static. Offer Off, respect reduced motion before first paint, stop when hidden and avoid continuous background loops. Defer advanced animation until profile utility, accessibility and resource use are independently established.

Celebrate describing a feature, expressing uncertainty, revisiting a proposal or completing a comparison regardless of correctness. Offer a private reflection and optional cosmetic leaf once per milestone. No incentives for volume, species rarity, precision of location, collecting organisms, disclosure, competition or correcting someone else. Keep existing earned decorations. Repeated saves cannot multiply them. No prices, trades, tokens, financial instruments or scientific privileges.
