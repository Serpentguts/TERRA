# Sprint 02.3.2.1 | Acquisition safety corrective review candidate

Parent 57e0cac1f83537730c437e13fa30de66fd74ecab. Corrective code 99819ba81e908ac19f277451435246c3be1a6567.
Read the [updated cases](SPRINT-02-3-0-THREAT-MODEL.md), [coverage map](SPRINT-02-3-2-ACQUISITION.md)
and [contracts](SPRINT-02-3-0-CONTRACTS.md).

## Corrective decisions

- HIGH-01. Eight failed controls reproduced across reserved, quarantined, released and corrupt
  acquisition assets. No reviewed association exists yet, so even ready acquisitions are ineligible
  for legacy symbolic delivery, write and addition paths. The shared guard checks asset dependencies,
  all proposed members, addition approval, final admission and receipt comparison. The reverse path
  records previously admitted symbolic uses and checks these and the operation registry before
  reserving a source. A finished stream cannot silently reclassify its source. Prior unrelated
  symbolic fixtures remain usable. This conservative separation needs an explicit future link contract.
- HIGH-02. Before correction 50 wrong full bodies (205,100 bytes) fit one 4,102-byte lease and a
  subsequent correct body was written. Now a bounded tuple shape and size check runs before hashing.
  A full mismatch charges one body and the plan's hash ticks, records failed status and fences the
  lease under the model lock, including on lost acknowledgment. No bytes are stored on this failure.
  Inventory reconciliation retains the reservation for a fresh claim or retires it at exhaustion.
  The per-operation maximum is six claims including inspection, hence at most six full hashes
  (24,612 input bytes and 390 modeled ticks at maximum size). Simultaneous capacity is reserved
  separately. Historical usage is retained even after release. The previous transfer test still
  requires a correct retry, now with a fresh lease after a full mismatch. Shape errors remain retryable
  before hashing. This is no rate limit on incoming network traffic or preflight calls.
- MEDIUM-01. Two controls reproduced permanent denial of unrelated reserved and ready status.
  Long-lived comparisons now select owner, asset and transitive parent epochs. Addition receipts
  project both stored and current terms, including old full-policy records. Fresh lookup and exact
  reserve replay work after unrelated markers. An unrelated head change can still interrupt a
  worker or invalidate an old ticket. Immutable worker checkpoints, global recovery, mapping and
  witness checks remain intact. Related restrictions still fail closed. No live data migration.

## Local verification

The unchanged independent probe script went from 161/172 to 172/172. All 11 failures have named
permanent controls in test_acquisition_safety.py plus five adjacent tests covering failed responses,
concurrency, member substitution, reverse ordering and historical receipts. All 237 original
Python names remain. Windows unittest discovery passed 253/253 including five live PostGIS
cases, no ResourceWarnings. JavaScript passed 94/94. Sequential Chromium passed 23/23 without
retries including 28/28 integrity cases. The frontend was unchanged and ran alongside backend work.

Earlier independent sets passed 35/35, 8/8 and 32/32 plus separate reverse certification. The
192-case matrix and 10 synchronized disposal schedules passed. The marker won all ten synchronized
runs. Earlier deterministic order controls still apply. The 172 include 24 barrier schedules with
unconstrained and ordered cases. Six combined lost-response, rollback, hold and stale-worker controls
passed. Independent lock observation saw blocking then denial. A separate old-format receipt control
passed. These are bounded local checks, without hosted CI.

An initial harness launch outside the worktree could not find Alembic configuration. Running from
the worktree succeeded. Disposable PostgreSQL 16/PostGIS 3.4 empty and populated 0005 upgrades
to head, repeated upgrades and drift checks passed. Full synthetic record comparisons preserved 16
rows across 13 application tables and 8,500 spatial references. No schema change.

## Remaining requirements

All 52 cases retained. E03, E04, E05, E11 and E31 stay partial. E48, E50 and E52 retain
model-level coverage. E40 and E42 stay partial. Totals remain 19 model, 27 partial and six deferred.
Keep LOW-01, provisional 90-day receipt retention and every inherited architecture and production
gate. SIM1 cannot establish JPEG sanitization, OS isolation or actual CPU, bandwidth and storage
limits. No public admission, physical erasure, real evidence, external storage or observation linkage.
The PostgreSQL catalog does not persist these model counters or coordinate independent object writes.
Real crash handling, independent restriction history, restoration, authorization, telemetry,
retention governance, parser isolation and distributed durability require separate verification.
No model result establishes scientific validity or reward eligibility.
