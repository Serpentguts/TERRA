# Sprint 02.3.2.2 | Processing budget integrity and completion

Parent b5707f60de384c22ae2b4bcc8e340c5fce2f249c. Code 8a780ebd08de036b4187c7de00bcc4d4a38a220d.
See the [register](SPRINT-02-3-0-THREAT-MODEL.md), [coverage](SPRINT-02-3-2-ACQUISITION.md)
and [prior corrections](SPRINT-02-3-2-1-REMEDIATION.md). This amendment supersedes the shared
six-claim limit and the assumption that claim count bounds all hashing.

## Accounting contract

1. Reusable capacity continues to reserve concurrent costs per principal, workspace and system.
   An unspent reservation is not permission to start work. A claim checks intake allowance.
   A full body must pass a second atomic debit under the model lock before hashing. Invalid tuple
   shape or length is rejected before hashing. This local preflight cannot meter incoming traffic.
   Unused capacity can return only through the existing fenced state transitions. Orphan bytes remain
   charged. No deletion is inferred from missing inventory or a failed operation.
2. Spent processing is independent of capacity. For N pixels the model uses a pass cost of
   1 + ceil(N / 64), at most 65 ticks. Before a full transfer, charge six passes even if it fails.
   This conservatively funds one intake, one quarantine reread, two render passes (source check
   and transformation), and two promotion rereads. The per-phase charges record attempted work.
   Prepayment and attempted work are two views of the same expense, never additive counters.
   The authoritative meter records even a debit with a lost response. Job transfer counters alone
   cannot establish consumption. No early release, fresh key, grant rotation or job restart refunds it.
3. The first downstream pass of each phase is tied to the scoped operation and immutable source.
   Repeated phase work and ready status verification instead debit a separate retry pool.
   A failed reread records its adapter image token(s). Only consecutive repeats of the latest
   rejected image tuple at that stage are suppressed. A, A, B, A can hash three times.
   Alternation consumes the bounded retry allowance. There is no permanent rejection cache. Replacing the image permits a bounded recheck only after normal
   authorization, deadline, worker, mapping and integrity checks. The token never proves integrity.
   A new candidate always needs exact-generation verification. A read may be throttled even on a
   ready job. No network read or actual codec is involved.
4. Each operation can claim up to six transfers and independently up to five inspections. A sixth valid
   transfer still has its first inspection and promotion capacity. Failure, expiry, retention,
   storage limits, revocation and recovery can block progress. Neither a new worker nor a retry
   refreshes stale authority. Unknown adapter writes retain their reservation and block automatic
   reconciliation. The driver has no independent resolution service for such writes. A known adapter
   refusal requires reconciliation before a fresh claim. A committed cell with lost reply remains
   recoverable by checking witnessed status.

### Provisional simulator limits

Use fixed non-overlapping 180-clock-tick windows starting at zero. All three scopes must fit before
a debit is published. Totals are indexed by window and scope, independent of job key and credential.
A new window starts with full budgets. No carryover of unused general allowances or borrowing.
Already funded downstream passes stay bound to their individual source and valid lease limits.
A window boundary permits a burst across two windows. This is not a rolling rate guarantee.

| Scope | Intake plus mandatory work | Independent retries and reads |
|---|---:|---:|
| Principal across workspaces | 2,340 ticks | 780 ticks |
| Workspace across principals | 2,340 ticks | 780 ticks |
| System | 3,120 ticks | 1,040 ticks |

These correspond to six, six and eight maximum-sized transfers per window. Smaller fixtures use
proportional ticks. Limits are synthetic defaults for review, not a proposed production SLA.
The independent meter Cell uses a separate surviving head, checks availability and rejects rollback
behind the last debit. Its publication does not refresh worker authority. A stale meter disables
admission until the latest image is restored. The trusted clock, surviving anchors, lock and
atomic memory operations are assumptions. Historical meter entries have no compaction policy.

## Verification evidence

- Original review script reproduced 119/125 on the parent. After correction all 125 outcome labels
  passed using two explicit harness adaptations. The former diagnostic cleanup after a sixth
  success now checks that cleanup of ready evidence is denied. The key-rotation loop accepts
  prevention before work, requires denial at claim if already reserved, and checks six total hashes.
  All original outcome names retained. No candidate tests were removed or relaxed.
- R1 measured eight repeated hashes before and one after in each injected adapter refusal,
  quarantine, render and promotion case. R2 at a single tick fell from 18 to six maximum transfers,
  73,836 to 24,612 bytes and 1,170 to 390 transfer-pass ticks, with 2,340 prepaid ticks.
  R3 reached ready after five failures and a valid sixth transfer. No orphan was produced.
- All six failed controls have permanent coverage in test_processing.py alongside six additional
  tests for replenishment, scopes, restarts, unknown outcomes, retry limits, concurrency and recovery.
- Local Windows Python 265/265 with every prior name retained, zero ResourceWarnings and five live
  PostGIS tests. JavaScript 94/94. Sequential Chromium 23/23 without retries including 28 integrity
  cases. Unchanged frontend ran alongside the isolated model work. No hosted CI.
- Unchanged 172-case review passed. Earlier 192-case matrix and 10 synchronized disposal schedules
  passed (marker first in all ten). Original checks 35/35, 8/8 and 32/32 plus reverse certification
  passed. Six combined rollback, lost-response, hold and stale worker repetitions passed.
  These bounded concurrency samples do not exhaust interleavings.
- Disposable PostgreSQL 16/PostGIS 3.4 empty and populated 0005 to head upgrades twice and drift
  checks passed including post-probe verification. Compared 16 application rows across 13 populated
  tables and 8,500 spatial references. No database schema change.

E03, E04, E05 and E31 remain partial. All 52 cases retained with 19 model, 27 partial and six deferred.
E40 and E42 remain partial. Retain LOW-01, provisional 90-day receipt retention and every inherited
production gate. PostgreSQL does not enforce the simulated processing ledger. Real media sanitization,
physical memory, CPU, bandwidth, request limits, distributed atomicity, durable restoration witnesses,
privacy replay, authorization, telemetry, deletion evidence and retention governance are unverified.
No external storage, real ingestion, inference, public endpoint, original vault or scientific/reward effect.
