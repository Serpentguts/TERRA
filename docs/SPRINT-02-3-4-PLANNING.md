# Sprint 02.3.4 | Retention, disposal, relocation and isolated recovery

Planning proposal for independent review. Baseline v0.2.0-evidence.3 at
023c6c1ebcf7811c562d5520747492b388ba93d9. No implementation authorization.

Read with [architecture](SPRINT-02-3-0-ARCHITECTURE.md), [contracts](SPRINT-02-3-0-CONTRACTS.md),
[threat model](SPRINT-02-3-0-THREAT-MODEL.md), [roadmap](SPRINT-02-3-0-ROADMAP.md)
and [current register](SPRINT-02-3-3-ASSOCIATIONS.md). The entry decisions HIGH-07,
MEDIUM-08 and MEDIUM-09 continue to govern.

## Where the current implementation stops

| Existing boundary | Consequence for this increment |
|---|---|
| associations.py Gate.release and cutover block pending journal entries. Associations.submit can acknowledge an exact retry in live mode. | Recovery needs a separate maintenance decision that works without a user session, volatile comparison payload or permission to disclose. |
| Gate._pending protects historical membership. Acquisition.dispose excludes every asset with a job. Model.dispose handles symbolic bindings. | Keep those guards. Introduce a separately authorized path for individual synthetic physical copies. The placeholder binding is insufficient to identify an acquired derivative. |
| Gate._job_costs still charges retained bytes. Acquisition._inventory expects source and output for ready jobs. | Permanent evidence history must survive legitimate absence. Inventory must distinguish expected presence, confirmed disposition and unexplained loss before any capacity can be returned. |
| Associations.deliver tracks outstanding chunks and volatile cursors. Model.release requires no active streams. | Losing a cursor can strand release. Fence the old writer and account for every outstanding admission before clearing a slot. |
| Migration 0007 records immutable events, membership, claims and holds. | PostgreSQL supplies transactional facts. A restored catalog alone cannot certify current restrictions, surviving replicas or an irreversible operation. |

## Proposed implementation sequence

Each increment depends on the preceding exit checks. Use generated fixtures, disposable PostGIS,
existing dependencies and separate failure-injectable memory stores. No external services,
real media, original vaults, user migration, public routes, inference or blockchain.

### A. Establish inventory and recover pending outcomes first

Record immutable scoped operation and attempt, observation and revision, asset, evidence revision,
generation, classification, lineage, copy ID and exact version, policy reference, hold sequence,
approval and witness references. Keep facts, payloads, points, filenames, credentials and URLs
out of receipts and diagnostics. Reuse existing identities. Track quarantine, derived output,
orphans, historical replicas, caches and backups separately. Unknown inventory blocks disposal.
Any later schema proposal must be additive and independently reviewed before use.

Use one conditional decision over mode, transition sequence, recovery epoch R, mapping epoch M,
all applicable owner, workspace, asset and ancestor policy epochs P, and store checkpoints.
Order competing operations under the same generation guard. Never refresh part of a ticket.
Serialize in the simulator. Keep external I/O outside database locks. Never claim cross-store
atomicity. Maintain independent ordered histories and surviving checkpoints for reconciliation.

| Isolated maintenance input | Permitted outcome |
|---|---|
| Exact witnessed operation, authoritative committed revision and matching membership, receipt and holds | Complete missing acknowledgement once. Preserve later restrictions. No content response or new user effect. |
| Independently attested noncommit bound to operation, attempt, scope, writer fence and current R | Retire that attempt only. Preserve the key, newer markers and monotone epochs. No retry with old authorization. |
| Missing receipt on a restored or lagging primary, inconsistent proof, or unavailable authority | Remain pending. Block release and cutover. Require independent reconciliation. |
| Abandoned stream | Stop new admission. Drain or prove the prior sender fenced, invalidate cursor and outstanding nonce, then close once. Timeout alone cannot free the slot. |

Require distinct maintenance authority for reconciliation. It grants no read, relink, deletion,
consent or ownership power. Reject obsolete proofs after any checkpoint change. Test restart
without prompts, cursors or saved terms. Never replay an old worker to obtain proof.

### B. Exercise retention and disposal on synthetic copies

Default to indefinite protection where policy, time, grace, classification or inventory is unknown.
Use explicit test-only retention deadlines and a deterministic clock. Keep original local evidence
outside every disposal plan. A retraction permanently denies use and places bytes on hold.
Record releases as new scoped decisions referencing individual holds. Never edit historical rows.
Every applicable hold must be independently released. Removing a hold never restores visibility.

1. Require expiry plus grace, complete stable dependency traversal and no active link, unresolved
   intent, lease, stream, hold, repair or relocation. Preserve scientific lineage and uncertainty.
   Restriction alone, lack of membership, quota pressure and receipt age provide no delete authority.
2. Obtain a separate disposal decision naming policy, reason and exact physical version. Recheck
   eligibility immediately before committing the conditional claim, token and outbox together.
   An earlier hold cancels authorization. A later hold records an incident, stops unissued work
   where possible and protects remaining copies. Never promise recovery after claim.
3. Witness the claim independently before simulated dispatch. Bind R, M, replica, version,
   generation, operation and token. Recheck at the adapter. Lost replies require exact-version
   inspection. Retry only the same still-authorized conditional effect. An obsolete claim may
   record proof about its old copy only. Never transfer it to a replacement.
4. Keep claimed, absent and verified separate. Require authoritative per-copy absence or expiry
   proof. Unexpired backups keep overall disposal pending. Retain tombstones and spent keys.
   Reconcile physical charges once per proven copy. Never refund processing history or double
   count archive relief. Preserve six scientific positions and the bounded retained-pair policy.
   Treat unexpected loss as an incident. Allow only verified identical repair under current
   authority with a repair event. Never silently substitute another generation.

### C. Rehearse replica relocation

Pause disposal, pin inventory and histories, copy privately and verify every exact version.
Replay intervening restrictions, holds and deltas. Fence and drain old requests, freeze writers,
compare tails and publish the new map with M+1 in one conditional decision. Keep old copies
denied, charged and inventoried. Rollback needs a new increasing M. Any unknown request blocks
cutover. Recovery supersedes unfinished relocation and invalidates old administrative approvals.

### D. Rehearse disaster restoration

Allocate a fresh independent R before loading snapshots. Isolate all effects, invalidate grants,
sessions, prompts and workers, fence old writers and reconcile pending outcomes using A.
Replay histories twice against surviving witnesses, retaining the strictest restrictions and
all unresolved holds. Compare the restored catalog, inventory, audit and quota totals. Require
denial canaries and two distinct privacy and operations approvers at the identical frozen vector.
Recompare at release. Any change or outage invalidates both signatures of approval. Reopening
does not reinstate old consent. Already admitted chunks may arrive and released copies cannot
be recalled.

Zero acknowledged restriction loss assumes independent durable histories and a trusted surviving
non-rollback witness, serialized authority decisions and no path around the gate. Missing latest
authority, even with mutually consistent snapshots, means continued isolation. Destruction of all
authoritative history has no unconditional recovery guarantee.

## Deterministic exit checks

Use barriers before and after each stated boundary, both orderings for competing actions,
independent snapshot rollback, reply loss and restart of each affected store. Check exact
counts, unchanged unrelated scope, no duplicate effects and a successful authorized control.
These are proposed extensions of the existing cases. None is newly classified as executed.

| Cases | Fault and expected result |
|---|---|
| E20 E28 E43 E45 E48 | Lose SQL acknowledgement, restore an older primary and revoke consent. No second write or content. Exact proof settles once. A stale proof never cancels a newer restriction. |
| E11 E21 E22 E44 | Lose cursor after admission and restrict an ancestor. No next chunk. Only fenced closure releases capacity. Repeated cancellation preserves newer denial. |
| E03 E06 E10 E27 E51 | Race hold, new reference and claim. Repeat at full quota. Earlier protection prevents claim, later protection records an incident. No byte credit from unverified absence. |
| E30 E42 E46 | Lose claim and delete replies independently. Add a hold and advance M or R. Resolve the old copy without deadlock or current-copy deletion. Backup still present means no certification. |
| E13 E29 E37 E39 | Omit or corrupt a replica, delay old work and interrupt cutover with recovery. No partial publication. Clean cutover advances M exactly once. |
| E12 E34 E36 E38 E41 | Restore mismatched snapshots including erased metadata. Remove witness or advance P after approval. Deny release until repaired and twice approved. No resurrection of erased details. |
| E26 E33 E40 | Restore between removal and addition. Preserve denial across descendants. Only fresh unchanged terms can add. Scientific decisions and rewards remain separate. |

Keep all 52 baseline cases at 19 model-level, 29 partial and 4 deferred. E40, E42 and E48
remain partial. Carry forward LOW-01, the provisional 180-tick processing windows and 90-day
terminal receipt period, original LOW-A 39/43 versus consecutive-only 43/43, prior connection
timeouts and successful reruns, adjusted catalog fixture and single-order locking qualifications.
Future verification floor is 297 Python including 5 live PostGIS, 94 JavaScript and 23 Chromium
including 28 integrity cases. Repeat empty and populated upgrades, drift checks and full record
comparison including spatial references. Preserve all inherited production requirements.

## Approval decisions

Recommend approving A first with independent review before enabling synthetic disposal.
Decide maintenance proof issuers, separation of hold release and disposal authority, and
whether the next increment needs an additive SQL journal or can use existing SQL facts
plus independent simulated histories. Default to simulated histories for the first drills.
Keep retention schedules, backup expiry attestations, real provider fencing, physical capacity,
recovery objectives and governance sign-off open before production. No production release
or evidence deletion follows from this plan.
