# Sprint 02.3.4 A | Synthetic inventory and recovery reconciliation

Based on planning amendment 3542ee7 and v0.2.0-evidence.3. Internal opt-in fixture only.
Read with [planning](SPRINT-02-3-4-PLANNING.md), [contracts](SPRINT-02-3-0-CONTRACTS.md)
and the [permanent acceptance specifications](SPRINT-02-3-0-THREAT-MODEL.md).

## Boundaries

A trusted test composition root constructs RecoveryGate with a private engine and distinct
scoped Issuer handles for outcome, fence, gateway and maintenance. Use one gate per disposable
catalog. The existing Associations service supplies the staging and chunk boundaries.
No Flask registration, schema changes, provider or automatic background action. An issuer is
an in-process fixture capability. A UUID alone is insufficient. The host supplies the terminal
transaction and drain or fence facts. No production mechanism for deriving those facts is implied.

Attempt records bind immutable scope, command, operation, observation revision, ordered
generations, restrictions, original checkpoint and writer incarnation. A staged attempt and
its journal entry advance together. The underlying Gate still handles live acknowledgement
and definite rollback. The recovery service operates on pending attempts only. Losing a stage
reply and interrupting local abort cleanup simulates a precommit crash. Losing SQL success
acknowledgement is simulated by interrupting the subsequent gate acknowledgement.

1. Supply an independent positive terminal fact for the exact attempt. A missing receipt cannot
   create an abort. Conflicting terminal reports remain recorded for operator review. No
   automatic dispute clearance exists.
2. Enter recovery, excluding normal service traffic. Obtain a fresh independent fence for that
   attempt. A proof binds the decision inputs to the resulting checkpoint. The model serializes
   proof issuance globally. A newer proof invalidates older unused proofs even across scopes.
3. With current maintenance authority, compare SQL operation, receipt, event, ordered claims,
   generation versions and removal holds against the pending record. Abort additionally
   requires absence of both reservation and revision on the primary. Mismatch or unavailability
   leaves the journal pending. The model assumes all writers are fenced while reading SQL.
4. Record the disposition and journal transition in one witnessed model step. Retain spent keys,
   newer restrictions and holds. Recover only the disposition on repeated authorized lookup.
   No media, facts, point or credential is returned. A lost decision reply never repeats the effect.

Association chunk admission records opaque IDs, sender, sequence, revisions, byte count and
authority checkpoint independently of the volatile cursor. Normal continuation acknowledges
the previous chunk. An abandoned slot stays occupied until witnessed drainage or fencing in
recovery. Closing consumes the exact admission once. Accounted bytes may already have arrived.
The legacy symbolic stream interface does not acquire this new association history.

Inventory covers the synthetic adapter's source, derivative and orphan images keyed by version,
with scoped job, asset, classification and image identity. Existing jobs retain transformation
lineage. Check exact set agreement and adapter identities before recovery decisions and release.
The comparison uses immutable simulator images, not a physical byte scan or real repair proof.
Independent restarts and response loss use the inherited Cell snapshots and witness. The single
lock and coordinated in-memory commits do not establish independent physical durability.
No copy removal, refund, relocation, original vault or real restoration is implemented.

## Coverage delta

Retain all [52 earlier classifications](SPRINT-02-3-3-ASSOCIATIONS.md), including partial
E40, E42 and E48. This implementation assessment supersedes only the planning status of the
following eight cases. M means model-level, P partial and D deferred. Totals are 21 M, 31 P,
8 D across 60 cases, subject to independent review.

| Case | Status | Evidence or remaining requirement |
|---|---|---|
| E53 | M | Positive abort and commit, missing receipt, scope and issuer checks, contradictory reports and competing decisions |
| E54 | M | R and policy changes, fresh proof, restart and lost decision reply |
| E55 | D | Disposal witness and independent claim recovery |
| E56 | D | Hold release and disposal ordering |
| E57 | D | Physical allocation credits |
| E58 | P | Two streams, cursor loss, delayed close, drain, fence and lost reply tested. Independent sender process restart remains unverified |
| E59 | P | Stale inventory, missing copy, changed version image and repeat verification. No independent repair or restored replica proof |
| E60 | D | Combined migration and restoration drill |

## Verification

Windows discovery passed 309/309 including 12 recovery and 5 live PostGIS tests with
zero ResourceWarning. JavaScript 94/94, Chromium 23/23 in one run, integrity 28/28.
Empty application and populated 0006 databases upgraded twice to 0007 with clean drift
checks before and after discovery. Snapshots matched all rows of the 17 populated tables,
including 8,500 spatial reference rows. Generated fixtures only.

The pre-existing frontend suite was run during development before the final backend additions.
No frontend or route changed. This local run does not establish hosted CI status.
Keep LOW-01, provisional 180-tick budgets, bounded replacement capacity, provisional 90-day
receipt retention, prior verification qualifications and all inherited production requirements.
Maintain isolation when trusted history is missing. Production requires durable independent
witnesses, authenticated authorities, provider-side fencing and demonstrated restoration.
Stop for independent corrective review before any dependent increment.

## Sprint 02.3.4 A.1 | HIGH-01 corrective verification

On 84aa5c3 a detected missing copy stopped release, but restoring the identical adapter
image left both approvals usable at the original checkpoint. Both independent review
scripts reproduced the defect. Each passed 5/5 after correction, with four shared controls.
The inventory comparison now clears both approvals on a detected discrepancy under the
gate lock. Each approval performs fresh inventory verification. Reopening after restoration
requires two new, distinct operator decisions. This protects observed failures only.
No detection of unobserved changes between checks or distributed durability is claimed.

Three permanent E59 tests cover standalone and release-time discrepancies, repeat checks,
missing, substituted and extra copies, approval during a fault, exact restoration, partial
and same-operator approval, fresh dual release, and unchanged hold, decision and processing
records. E59 remains partial pending independent repair proof. All 60 classifications remain
unchanged at 21 model-level, 31 partial and 8 deferred.

Windows discovery passed 312/312 including 15 recovery and 5 live PostGIS tests, with zero
resource warnings. JavaScript passed 94/94 and Chromium 23/23 in one run including 28/28
integrity tests. Both disposable databases upgraded twice to 0007. Drift checks passed and
all records in the 17 seeded tables matched, including 8,500 spatial reference records.
No schema change. All prior production gates remain open.
