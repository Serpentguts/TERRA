# Sprint 02.3.2 | Bounded acquisition review

See [02.3.2.2 processing rules](SPRINT-02-3-2-2-PROCESSING.md) and [02.3.2.1 eligibility](SPRINT-02-3-2-1-REMEDIATION.md) for current behavior.

Baseline v0.2.0-evidence.1 at a059e19817a1416a5b22c19084b2514c77e8fba0.
Read the [architecture](SPRINT-02-3-0-ARCHITECTURE.md), [lifecycle](SPRINT-02-3-0-CONTRACTS.md),
[threat cases](SPRINT-02-3-0-THREAT-MODEL.md), [ordering](SPRINT-02-3-0-ROADMAP.md)
and [original custody coverage](SPRINT-02-3-1-CUSTODY.md). All existing requirements remain binding.

## Entry decision

Before implementation test_custody_interface.py reproduced four failures and three exception subcases.
7e89cd9 rejects action-inappropriate values before side effects, checks effective owner and ancestor
restrictions in denied(), separates directly_denied() diagnostics and normalizes malformed guards.
Two test drivers now pass operation identity only at the deleting transition. No assertions removed.
All five new tests pass. The internal driver still treats None as omitted. External schemas must
distinguish explicit null from absence and validate exact request fields before any future exposure.

## Acquisition contract

a59e508 adds a trusted in-process driver and 23 tests in test_acquisition.py.
Only generated SIM1 gray planes are exercised. Local preview models explicit warning and confirmation.
A plane has a fixed prefix, two one-byte dimensions, one byte per pixel and no ancillary fields.
Unknown formats, appended metadata, embedded extra frames and truncated streams fail closed.
Pixel content could still disclose location or encode arbitrary data. No real parser or user input.

1. Seed an owned synthetic asset. Issue specific upload, inspect, promote and inventory grants.
   Bind the scoped operation key to one immutable plan, uploader grant and policy/recovery/mapping
   epochs. Repeating reserve returns current authorized status. Conflicting plans and released keys fail.
2. Claim a fresh lease and random source version. Submit at most 64 nonempty byte segments in one
   bounded operation. Verify exact length, SHA-256 and structure before writing. Reread the pinned
   version and custody class before quarantine. No multipart resumption or network transport.
3. A separately authorized inspector pins a new derivative version, rereads the source and rebuilds
   the raster from pixels. Independently recheck structure and identity-transform digest before ready.
   A fresh promotion ticket and the original inspector checkpoint must both pass. Store opaque lineage,
   method and parameter versions, operator, unknown uncertainty and unverified client processing.
   Never update the original, a scientific decision, ownership, observation association or reward.
4. Use status after an unknown outcome. An exact acknowledged phase is not executed twice.
   Only the matching worker purpose receives its current lease. After expiry, authorized inventory
   can fence the old lease, isolate written residue and permit a new claim where policy allows.
   Missing expected bytes, unrecognized objects, stale checkpoints or component outages block work.
   No absence inference from listing omission. Only never-written capacity or unused resources
   can be reclaimed. Written orphan bytes stay charged. A hold blocks reconciliation. No automatic
   deletion or disposal of these assets, including unlinked ones. Recovery can remain blocked.
   A new policy, recovery or mapping epoch cannot silently adopt an earlier upload.

## Bounds and failure assumptions

Reservations charge the exact synthetic plan before staging, including both replica copies.
Per view maxima are 4,102 compressed bytes, 4,096 pixels, 16,396 modeled memory bytes,
8,204 scratch bytes, 65 processing ticks, 4,102 output bytes, 8,204 stored bytes, one slot
and two potential orphan objects. Principal and workspace limits each equal six maximum views,
system limit eight. All dimensions accumulate independently. A replacement must also fit alongside
any retained residue. Six transfer and five inspection claims maximum per operation. A lease expires at the earliest grant,
180-tick reservation deadline or work allowance plus two handoff ticks. A trusted driver advances
the synthetic clock. No real wall-time, CPU, Python heap, process or sandbox enforcement.
Ready jobs conservatively keep their entire reservation. Written quarantine is private and retained
pending a separately approved disposal protocol. There is no background garbage collection or
unbounded-use service. Test harness state such as historical keys and tickets has no compaction.
Global head changes can conservatively invalidate unrelated workers. Reconcile after expiry.

MemoryAdapter models conditional creation and exact reread. Independent Cell images for jobs,
objects, orphan inventory and inherited authorities support outage, rollback and lost-response tests.
The single lock and witnessed commit assume atomic simulated transitions. Stored object and job
publication in one simulator step cannot prove recovery across real independent writes. An unknown
inventory mismatch stops progress pending separate investigation. Worker checkpoints are volatile.
PostgreSQL migration 0006 still enforces the existing catalog only. No new database schema or routes.
No evidence persistence, distributed durability, parser isolation, sanitization or erasure claim.

## Verification

Windows local run on generated fixtures, 237/237 unittest discovery including 5 live PostGIS,
zero ResourceWarnings. Node 94/94. Sequential Chromium 23/23 without retries including 28/28
integrity. Frontend ran against the unchanged frontend and Flask application while isolated model
work proceeded. Disposable PostgreSQL 16/PostGIS 3.4 upgrades to head twice and Alembic check
passed on empty, extension-initialized and populated 0005 databases. Full row comparisons preserved
16 synthetic application records across 13 tables and 8,500 spatial references. No new custody rows.
The first maximum-size test caught a four-byte discrepancy in the modeled memory ceiling.
Corrected the constant to match the formula and reran. No hosted CI or deployment.

## Gates

Keep LOW-01 open and receipt retention of 90 days provisional. All prior identity, privacy, independent
restriction durability, witness, restoration, double approval, provider relocation, retention, logging,
governance and original-vault gates remain. Before real decoding, separately approve a maintained codec
in a resource-constrained networkless worker with no linked-store access, or an isolated external
decoder with pinned executable provenance and patch management. Both need hostile-file tests,
actual CPU and memory enforcement, metadata and preview controls and independently validated output.
No new dependency is needed for SIM1. No external providers, real media, inference or blockchain.

## Acceptance map

M denotes inherited model evidence, P a partial exercise, D deferred. The 19 M, 27 P and 6 D
rows reflect 52 specifications. Seven D rows move to P only. The new P evidence refers to tests in
test_acquisition.py. Other rows inherit the prior custody tests and gates. Gate numbers refer to
the 02.3 roadmap. A gate identifies required verification, not permission to proceed.

| Case | Status | Evidence or remaining work | Gate |
|---|---|---|---|
| E01 | P | Scope and foreign lease checks. Real sessions and all phases pending | .2 repeat |
| E02 | P | Strict SIM1 structure and clean output. Actual JPEG, preview and warning UI pending | .2 repeat |
| E03 | P | Scoped processing, fixed-window limits and reusable capacity. OS limits pending | .2 repeat |
| E04 | P | Metered corrupt rereads and bounded repair. Actual media delivery and repair pending | .2 repeat |
| E05 | P | Adapter refusal, unknown outcomes and sixth transfer completion. Independent external writes pending | .2 repeat |
| E06 | P | Six interrupted synthetic views. Ordered association and manifest recovery pending | .2/.3 |
| E07 | D | Competing observation links | .3 |
| E08 | P | Synthetic addition approval expiry and wrong revision. No spatial mutation | .3 |
| E09 | D | Authenticated browser switch | .5 |
| E10 | P | Hold precedence and disposal order. External deletion deferred | .4 |
| E11 | P | Symbolic chunk and membership gates in both orders. Actual delivery deferred | .3 |
| E12 | P | Independent image rollback. No full restoration of observations | .4 |
| E13 | P | Stale cutover invalidation. No actual replica transfer | .4 |
| E14 | P | Parent ownership, immutable DAG and missing parent. Scientific review deferred | .5/science |
| E15 | P | Catalog DEBUG and sanitized model denial. Provider telemetry deferred | .5 |
| E16 | P | Existing observation diagnostics and symbolic witness loss. No integrated commit | .3 |
| E17 | D | Private inference disabled | .5/future |
| E18 | P | Empty, populated and legacy upgrades plus baseline journal suite. No importer | .5 |
| E19 | D | Multipart disabled | .5/future |
| E20 | P | Authority outage, resolution proof and approval invalidation. No external journal | .4 |
| E21 | M | Marker blocks old ticket, prior streams finish | .3 |
| E22 | M | Repeated cancellation preserves newer withdrawal | .3 |
| E23 | P | Promotion revoked in both orderings via synthetic grants. Real session gate pending | .2 repeat |
| E24 | P | Foreign key, revoke and inventory limits. Independent maintenance credentials pending | .2 repeat |
| E25 | P | Four scoped writes with identical and distinct inputs. Timing and cache analysis pending | .2 repeat |
| E26 | P | Fresh post-removal fixture approval only | .3 |
| E27 | M | Early hold blocks claim, late hold records incident | .4 |
| E28 | P | Old primary blocks retry until witness matches. Missing-byte repair deferred | .4 |
| E29 | P | Old ticket and grant invalidation. Actual queued workers deferred | .4 |
| E30 | P | Stale delete after cutover and rollback rejected. Physical delete fencing deferred | .4 |
| E31 | P | Witnessed processing debits and separate completion allowance. Physical enforcement pending | .2 repeat |
| E32 | D | Authenticated browser history and previews | .5 |
| E33 | P | Multi-parent suppression. No ledger integration | .3 |
| E34 | M | Opaque transformation preserved, calibration erased and old image blocked | .4 |
| E35 | D | Actual association replay comparison | .3 |
| E36 | M | Outage invalidates prior approvals, latest vector required | .4 |
| E37 | M | Recovery supersedes paused cutover | .4 |
| E38 | M | Marker invalidates both release approvals | .4 |
| E39 | M | Single stale fields and forged refreshed ticket rejected | .4 |
| E40 | P | Post-removal fresh terms, unrelated change and expiry barriers | .3 |
| E41 | M | Joint rollback including witness denied by surviving anchor | .4 |
| E42 | P | Lost claim reply reconciled from committed state, late hold blocks disposal | .4 |
| E43 | M | Lost registry and primary replies, one symbolic generation | .3 |
| E44 | M | Two outstanding unit chunks, no further admission after marker | .3 |
| E45 | M | Aborted marker, competing withdrawal, fresh sign-offs | .4 |
| E46 | M | Claim replay, late hold, replica isolation across M and R | .4 |
| E47 | M | Complete attempt checkpoints, authorization and loss barriers | .2/.3 |
| E48 | M | Historical scoped receipts and conflicting intent checks | .3 |
| E49 | M | Typed version binding and foreign scope denial | .2 |
| E50 | M | Owner and dependency epochs, unrelated reserved and ready controls | .3 |
| E51 | M | All disposal stages, pending ancestors, competing claim and hold, obsolete map | .4 |
| E52 | M | Strict terms and eligibility for every member, admission and lookup | .3 |
