# Sprint 02.3.0 | Lifecycle and proposed API contracts

Design only. Inherit the [02.0 contracts](SPRINT-02-0-CONTRACTS.md) and [custody model](SPRINT-02-3-0-ARCHITECTURE.md).
All paths below are proposed under /api/v1. Implement internal synthetic services first. No browser or public route is authorized.

## Requests and representations

Require authenticated session, workspace context, active scoped grant and object ownership. Require trusted origin and CSRF checks on writes. Bind each command to a stable UUID Idempotency-Key scoped by principal and workspace across actions. For observation create it equals client_id. Never accept an owner, bucket, path, external URL, approval status or measured digest as authority from a client.

| Request | Required terms | Authorized result |
|---|---|---|
| POST /evidence | Kind, derivative class, type, exact length, expected transfer digest and purpose. Reserve quota atomically. | 201 opaque asset ID, E, expiry and bounds. No public locator. |
| PUT /evidence/{id}/content | Current reservation version, exact bounded stream and transfer digest. One immutable upload per reservation. | 202 after quarantine is durable and recorded. Reconcile lost replies through status. No overwrite. |
| GET /evidence/{id} | Owner for pending work. Linked reviewer projection deferred. | 200 allowed state, E, expiry if pending, permitted dimensions and strong representation ETag. No digest, raw metadata or provider version. |
| GET /evidence/{id}/content | Current linked, inspected derivative and valid purpose. | 200 bounded authorized bytes, private no-store, fixed safe type, no sniffing, no redirects or shared caches. Initially disable ranges and public previews. |
| PATCH /evidence/{id} | Owner validator for this URI and cancel of unlinked reservation only. | 202 fenced cleanup. No direct mutation of linked evidence. |
| POST /observations or PATCH /observations/{id} edit | Ordered distinct evidence_ids plus matching ordered expected versions. Each version pins E and an opaque G reference obtained from authorized ready status. PATCH requires owner observation validator. | 201 create or 200 edit with ID, O and validator. An omitted edit list preserves membership. Explicit removal or replacement requires confirmed retraction terms and the restrictive protocol below. |
| PATCH /observations/{id} privacy or withdraw | Single typed command, current observation validator and explicit requested scope. | 202 while fenced, 200 after finalization. Withdrawal leaves a minimal tombstone. |
| GET /operations/{id} | Same principal and workspace, primary read, fresh authorization. | 200 minimal outcome and permitted current reference only. No historical facts, byte proof or content permission. |

Expose opaque G only to the owner selecting ready or current assets. Keep one validator per URI and projection. Reject missing PATCH validator with 428, malformed, wildcard or multiple with 400, weak or stale with 412. Contradictory versions or changed key terms yield 409. Check authorization before returning conflict or existence. Use 401 for absent session, 403 for action denial, uniform 404 for inaccessible or absent objects, 413 for size, 415 for format, 422 for invalid terms, 429 for throttling and 503 for unavailable authority. Return only stable code, request ID and explicit retry eligibility on errors.

Pilot bounds from 02.0 are 32 KiB JSON, six photos per observation, 8 MiB per file and 20 megapixels decoded. Initially allow only single-frame JPEG derivatives. Enforce per-principal, workspace and system totals including pending bytes, decoded memory, CPU, time, queue and concurrent reservation limits. Deny admission if budgets are undefined or unavailable.

## Two stores and crash boundaries

PostgreSQL owns transitions. Each transition checks prior state, E, attempt epoch, expiry and current deny fences, advances the affected state version and records a minimal event. Use server time. Release locks before storage or parser work. Workers have narrow capabilities and cannot act as owners.

1. **Reserved to uploading.** Commit reservation and receipt first. Claim a bounded lease, increment its epoch and allocate a never-reused key. Reject concurrent claims. Count bytes while streaming and calculate SHA-256 via a maintained standard library. Compare measured length and digest with declared terms, then reread the exact stored generation and compare again. A mismatch rejects the attempt. An uncertain write remains isolated until reconciled.
2. **Uploading to quarantined.** Record only the verified attempt by conditional update. Lost database acknowledgment requires status lookup. If the write succeeded but metadata is absent, recover only against the matching durable intent and verified generation. Otherwise isolate it as an orphan. An expired lease permits a new epoch after reconciliation. Late workers can never publish their key.
3. **Quarantined to inspecting to ready or rejected.** Claim by version. Decode in a networkless, resource-limited sandbox. Reject malformed, ambiguous, oversized or trailing payloads. Re-encode separately, inspect output and verify its own digest and length by reread. Commit ready only with the pinned output generation and approved policy. Retry worker failure with a new lease and fresh key. Keep rejected bytes inaccessible. Dispose of transient inputs separately from live outputs.
4. **Ready to linked.** Require unexpired ready state for new members. Retained members must still belong to this observation at the expected version. Lock and validate all members before any link changes. A rollback leaves the prior set intact. Upload expiry no longer governs linked members.
5. **Linked to held or missing.** Retraction closes active membership, records a permanent deny tombstone and places bytes on hold. Missing or corrupt generations block delivery and downstream decisions without changing the declared count. Restore only a verified byte-identical replica under current authority with a repair event. Otherwise require explicit replacement. No automatic reactivation after retraction.
6. **Expired, rejected or released hold to deleting to deleted.** After approved grace, lock the exact generation and check every link, derivative dependency, hold, lease, unresolved receipt and restore fence. Commit an irreversible deletion claim and outbox token together. Once claimed, deny new references and hold acquisition, escalate late preservation requests. Recheck token and version before conditional deletion. On timeout retry only that version after authoritative stat. Mark deleted only on confirmed removal or verified absence. Unexpected references or version mismatch stop cleanup. Reconcile inventories in both directions, including abandoned uploads and late orphan writes. Never bulk-delete by prefix or infer garbage from a missing database row.

Before delivery verify the pinned bytes in bounded private staging, then reauthorize and compare E, P and all ancestor gates before first release and each bounded chunk. Stop on revocation or loss of authority. A chunk authorized before a fence can already be in flight. No promise of recall. Do not cache authorization between requests.

## Atomic command boundary

Use READ COMMITTED and the existing sorted guard protocol. Lock principal and scope guards, session and grants, operation key, observation heads, consent, sorted assets and generations, links, assignment and decision heads, then dependent ledgers and outbox. Sort within classes. Revocation uses exclusive guards. A worker needing earlier locks restarts from the beginning. No external I/O while locked.

Recheck actor, context, workspace, ownership, expiry, fences and current versions after waits and before protected disclosures or writes. Bind any exact approval to the complete normalized command including ordered evidence, point, actor, session generation, purpose, destination, workspace and expected O. Consume once in the final transaction. Deny exact mode without approved non-restorable staging. Reject stale terms even when only evidence order changed.

Commit observation, ordered links, revisions, eligibility invalidation, receipt, audit and outbox together. Enforce unique live membership and expected row counts in the database. A changed O or E aborts the entire command. A rejected command has no success event. Record sanitized denial separately after rollback. No scientific decision or award in this transaction.

Compare operation type, target, normalized terms, versions, ordered members and consent event against authorized current state for replay. An unchanged committed operation returns its existing result without consuming consent again. Never repeat effects. If state advanced, terms cannot be compared safely or an asset was withdrawn, return conflict or suppress inaccessible references. Upload retries use status, never assume identical bytes from a declared digest. Retain transfer comparison data only in restricted staging. No payload hashes in receipts. Proposed terminal receipt window is 90 days, pending until resolved, then non-reusable key tombstones through workspace life and all backup and retry windows.

Follow [02.2.2 outcomes](SPRINT-02-2-2-REMEDIATION.md). Confirmed rejection and retryability are separate. Retry only approved transient rollbacks with bounded backoff and the same key. Unknown commit means reconcile on the primary first. Pending means wait. Missing after uncertainty requires proof of noncommit or manual reconciliation. Never invent a new key or trust a replica miss.

## Offline and interrupted work

Keep account-free local capture independent. No implicit sync on login, reconnect or background wake. Show account, scope, redactions, missing views and size before sending. Preserve local files, draft edits and save receipts even after success. No durable account queue on shared devices. Expiry locks the UI, revokes object URLs and discards stale results. Reconfirm unsent work after restart. Compare current local revisions, privacy and deletion state before each resend. Reconcile restrictions first. An offline restriction is locally effective but remote enforcement remains unconfirmed until acknowledged.

Resume the six-view plan by querying each operation and asset. Keep ready items, restart only incomplete streams after fencing old attempts, then link the full ordered set once. Missing evidence blocks that record until explicitly replanned. Report confirmed, pending, skipped, rejected and conflicting totals. With a lost manifest require owner reconciliation before retry. Never delete local evidence to reclaim server quota.

Future off-grid multipart mode requires separate approval for protected device storage. Bind immutable ranges to reservation, epoch, part index, length and digest. Identical confirmed parts are no-ops. Reject overlaps, gaps, changed parts and old epochs. Assemble once under a fenced finalizer and verify the whole ordered stream independently. Never carry server permissions or expired location consent forward offline.

## Mandatory privacy and restore protocol

Apply [02.0 recovery ordering](SPRINT-02-0-ARCHITECTURE.md) to restriction, retraction, replacement that removes access, consent revocation and withdrawal across the complete descendant graph.

1. Preauthorize and register a durable independent marker with event ID, opaque scope, action, floor, sequence and server time. No payload. Unresolved markers block disclosure. If unavailable, freeze affected delivery and report unconfirmed. Never accept a restriction relying on the primary alone.
2. Under normal locks recheck terms and commit a deny fence and intent. Block descendants through ancestor checks immediately, invalidate capabilities and stop queued work. Resolve rejected markers only with proof of noncommit. Never infer permission from elapsed time.
3. Append independently by event ID. Finalize under lock against the fenced intent, advance versions once, purge obsolete geometry, suppress derivatives and write tombstones and receipt. A worker may finish only the authorized narrowing after session expiry. On failure retain denial. Confirm only after both stores agree.
4. Restore in isolation with old writers fenced, jobs and delivery disabled, sessions invalidated and consent discarded. Obtain an independently authenticated checkpoint and complete journal from a separate failure domain with separate credentials. Replay unresolved markers, restrictive floors, withdrawals and key tombstones even if the primary and outbox vanished. Require independent recovery of consumed operation identities before accepting replay. Ambiguous operations remain blocked.
5. Reconcile object inventory, versions, digests, permissions, links, holds and pending deletes. Quarantine unknown generations. Rebuild projections and purge stale caches. Never resurrect expired rights. Freeze writes for final tail comparison. Gaps, unverifiable history, changing tail or failed canaries block release. Require recorded operations and privacy approval and fresh consent for expansion. Rehearse before any production exposure.
