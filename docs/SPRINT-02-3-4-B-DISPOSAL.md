# Sprint 02.3.4 B | Synthetic retention and disposal

Based on 8923bd1afebc3c23c08d1101b807bb5a584b8c05. Read with the
[amended plan](SPRINT-02-3-4-PLANNING.md) and [Part A register](SPRINT-02-3-4-A-RECOVERY.md).

## Boundaries

Drill models one fixture-provisioned owner/workspace and one complete dependency
family under one lock. Its immutable manifest names the generation, replica, unique
version, charge category, byte count, deadline and grace. Only generated derivatives
and backup copies are accepted. All references are aggregate barriers for the entire
family. The fixture must supply a complete closure and clear a barrier only after its
last applicable dependency ends. There is no live graph traversal or cross-drill
registry. Unknown schedules block disposal. Ticks are deterministic and monotonic.

No model call reaches acquired objects, the PostgreSQL catalog, local originals,
association membership, lineage, processing budgets, science or rewards. In particular,
a credit here cannot replenish admission quotas or grant another archive allowance.
The six-position limit and bounded retained-pair policy remain unchanged. Integration
with real inventory and authoritative graph traversal requires separate review.

## Ordering and fault model

- Trusted fixture roles use distinct principal IDs and object capabilities. Preservation
  places individual holds including pending requests. An independent release officer
  names one hold. The event sequence invalidates preexisting decisions even after
  release. Retraction is permanent for this family. There is no delivery interface.
- A separate approver reserves a scoped key under the fixture expiry policy. Final claim
  rechecks time, barriers, holds, version, sequence and privacy, recovery and mapping
  epochs. One catalog entry is both the committed token and outbox. A proven unclaimed
  reservation may be retired. A committed operation can only return its original token.
- The independent witness reads the pinned committed entry. A separate executor can
  apply only the witnessed effect under the original checkpoint. A late hold records
  committed operations conservatively, including completed ones, and blocks unissued
  work. An obsolete unissued claim remains quarantined for manual review. Automatic
  reauthorization or replacement of that claim is outside B.
- Storage retains a symbolic tombstone. The inspector can confirm an already-issued
  exact effect across an epoch change. Charge relief requires a separate absence record
  and a unique allocation entry. Surviving backups remain charged. Certification is a
  current predicate over all copies and barriers. Backup expiry alone gives no credit.
- Fault injection can remove one present image before any claim. Only a separately
  approved identical image can repair that loss under a current checkpoint. Incidents
  survive repair. Post-claim discrepancies require manual reconciliation.
- Six independent restartable cells simulate the registry, catalog, witness, adapter,
  absence proof and accounting history. A trusted surviving supervisor retains exact
  latest images, roles, barriers, clock, epochs and decisions. Stale or unavailable
  histories block effects and certification. Holds can still be registered. This is
  a single-process model. It cannot establish physical erasure, independent durable
  authority, real provider fencing or safety after loss of the supervisor.

## B.1 ratified retrospective assessment

| Case | Status | Evidence |
|---|---|---|
| E55 | Model | Changed witness types now rejected. Lost claim and witness replies, catalog restarts before and after witnessing, stale catalog and contradictory proof |
| E56 | Model | Two individual holds, permanent retraction and two explicitly ordered worker schedules for hold versus claim |
| E57 | Model | Strict manifest coverage and changed credit tests now pass. Lost storage, inspection and credit replies, repeated reconciliation with a surviving backup, final proof and concurrent credit |

At v0.2.0-evidence.4 the committed pre-review assessment was 22 model-level,
33 partial and 5 deferred. Explicit retrospective ratification of A.1 and B.1
established 24 model-level, 31 partial and 5 deferred across the
[60 specifications](SPRINT-02-3-0-THREAT-MODEL.md). E55 and E57 returned to
model level after 53 original checks, 73 corrective scenarios and 30 combined
claim-restart and accounting schedules passed. This establishes neither physical
erasure nor distributed durability. E60 remained deferred. E40, E42, E48,
E58 and E59 remain partial. Ordered workers exercise both serial outcomes without
claiming exhaustive scheduler coverage. The adapter has no asynchronous provider
between checking a token and recording its effect.

Carry forward LOW-01, provisional 180-tick windows and 90-day terminal receipt policy,
the earlier LOW-A 39/43 and consecutive-only 43/43 qualification, connection timeout
history, adjusted catalog fixture, locking qualifications and all inherited production
gates. Retention schedules, backup attestation, recovery objectives and governance
remain open. No production deletion is authorized.

## Original Part B Windows verification

13 new disposal tests passed. The first full Python run had one PostgreSQL
connection timeout in test_explicit_workspace_grant_and_csrf while Chromium was
running. Cause unconfirmed. A separate complete rerun passed 325/325 including
5 live PostGIS with zero ResourceWarnings and unchanged timeouts. JavaScript
94/94, Chromium 23/23 without script retries, integrity 28/28. Disposable
PostGIS 16 / 3.4 upgrades from 0006 (populated) and from scratch (empty), repeated upgrades and drift checks passed. Full
pre-upgrade rows matched across 17 populated fixture tables including 8,500
spatial references. No schema changes or hosted CI in this increment.

## B.1 corrective decisions

Baseline 79aba0bf13e397662fba0f6c35247b6c2ec29993. The unchanged independent
matrix reproduced 14 failures in 53 checks. Both corrective runs passed 53/53.
Six new permanent test methods cover the failed expectations and additional
controls. All 19 disposal methods passed. Both accounting subcases initially
lacked clock advancement in the new fixture. With the clock set to the policy
boundary, both detected the original defect and passed against B.1.

- HIGH-01. Compare types and values recursively against the surviving supervisor
  at every live and repair check, including dictionary keys and nested claims.
  Reject a float equal to an integer or a boolean equal to a sequence number.
  Certification checks each manifest allocation for matching catalog, witness,
  tombstone, absence proof and exact integer credit. A numeric balance alone
  cannot certify disposal. The precision case uses a synthetic size of 2**53
  units plus one backup unit without allocating media.
- MEDIUM-01. During a declared loss, validate every store and the complete
  remaining inventory before accepting an end-of-dependency signal from the
  trusted fixture. Only the declared missing image may be absent. An existing
  link can remain in place throughout identical repair. Every other unresolved
  barrier blocks repair. Changes invalidate old permits. Membership, holds,
  retraction and charges survive repair. New use and disposal stay blocked
  during loss. The post-claim manual review boundary is unchanged.
- LOW-02. The first successful reservation pins approved_at to the deterministic
  tick. Lost-response reconciliation retains that tick while comparing current
  terms and authority. Time advancement cannot refresh a fenced decision.

These are model checks under the original trusted supervisor assumption.
No application schema, live data, provider or production policy changed.

## B.1 Windows verification

Python 331/331 including 5 live PostGIS, zero ResourceWarnings. JavaScript
94/94. Chromium 23/23 without retries including 28/28 integrity. Fresh and
populated disposable databases passed repeated upgrades and Alembic drift checks.
All existing rows compared equal across 17 populated fixture tables, including
8,500 spatial reference rows. No connection timeout during this run. Local only.
