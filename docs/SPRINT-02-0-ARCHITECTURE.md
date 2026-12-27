# TERRA Sprint 02.0.1 | Architecture review amendments

**Proposed design. No implementation or exposure approved.** Baseline [v0.1.0](https://github.com/Serpentguts/TERRA/tree/v0.1.0) at `d73133ba19fb37254ef74f5db34777d8d516b075`. Start here, then review the [threat model](SPRINT-02-0-THREAT-MODEL.md) and [contracts, import plan and delivery gates](SPRINT-02-0-CONTRACTS.md).

## Decision requested

Keep local use account-free. Add an optional private workspace using the existing Flask application and JavaScript frontend, PostgreSQL, PostGIS, SQLAlchemy Core and Alembic. Start with individual observations and sanitized evidence. Defer team sharing, public discovery, original-file custody, mobile clients and external publication to separate reviews.

No dependency changes in this increment. A maintained authentication or session library may be proposed in a separate change with protocol fit, provenance, license, pinned direct and transitive dependencies, vulnerability review, supported update path, negative tests and rollback documented. Standard provider and library security mechanisms are permitted. No blockchain dependencies, wallets, transferable assets or custom cryptographic implementations. Never hand-build token signing, verification or key management.

## What ships today

| Baseline evidence | Behavior | Consequence |
|---|---|---|
| [server.py](../server.py) 30-34, 77-167 | Asset allowlist, loopback default, optional outbound proxies, iNaturalist posting off by default. No foundation database routes. | Keep the allowlist. Review every existing proxy before opening network access. |
| [app.js](../app.js) 5, 523-682 and [photos.js](../photos.js) 1-15, 53-110 | Local journal and separate IndexedDB JPEG copies. Receipts recover partial saves. JSON excludes photos. | No automatic sync. An observation ID alone cannot prove evidence arrived. |
| [field.js](../field.js) 204-315, 480-625 | Revision checks, Web Locks where available, durable attempts and cleanup checks. | Retain local protections. Server decisions cannot depend on cooperative browser locks. |
| [local-data.js](../local-data.js) 1-40 | Legacy local grid and WGS84 have different semantics. Hidden withholds location. | No invented GPS, centroid or inferred precision. |
| [schema.py](../terra_foundation/schema.py) and [services.py](../terra_foundation/services.py) 19-51 | Provisional owner, nullable client ID, unique owner/client pair, exact-only point, duplicate returns old ID without payload comparison. | Unsafe to expose directly. Existing references do not establish ownership. |
| [services.py](../terra_foundation/services.py) 53-94 | Row lock, reviewer decision, nonblank evidence reference and latest-review policy. | Add reviewer qualification, evidence custody, revision binding and reversal accounting. |
| [migrations/env.py](../migrations/env.py) and [initial migration](../migrations/versions/0001_foundation.py) | Explicit migrations, extension-aware drift checks, destructive downgrade disabled. | Preserve history. Rehearse forward repair and restore. |

## Boundaries and data flow

```text
Existing browser UI ---- local mode ---- localStorage + IndexedDB
       |
       +-- explicit private operation over HTTPS --> Flask /api/v1
                                                    | session + CSRF + policy
Managed identity provider <-- login callback -------+
                                                    | application services
                                                    +-- SQLAlchemy transaction --> PostgreSQL / PostGIS
                                                    |                                | outbox
                                                    +-- private media staging        v
                                                         ^                     restricted workers
                                                         +-- inspect, sanitize, reconcile
```

Keep domain writes in one PostgreSQL transaction. Media storage and the independent restriction history have separate failure modes, specified below. Use a separate restricted worker process. Never hold database locks over remote calls. No upstream publication is implied by saving.

## Identity and session lifecycle

- Local profile, display name, browser ID, email and iNaturalist token never establish server identity. Use a managed OpenID Connect provider. Flask handles authorization code exchange with PKCE, exact callback allowlisting, one-time state and nonce bound to the login session. Require validated issuer, audience, expiry and provider signature via a reviewed provider integration. Reject unexpected issuers and replay. Never implement token validation primitives. If a supported integration cannot meet the dependency constraints, keep login disabled pending review.
- Map unique (issuer, subject) to an internal immutable UUID. No email-based account merging. Require recent reauthentication for linking, privacy expansion, privileged changes and recovery. Recovery revokes active sessions and triggers an audit event. Suspend access immediately on account disablement.
- Use opaque server-side sessions in PostgreSQL. Browser receives a host-bound Secure, HttpOnly, SameSite=Lax cookie with Path=/ and no Domain. Rotate the session and CSRF context on login or privilege change. Proposed inactivity limit 30 minutes, absolute limit 12 hours. Require provider MFA for privileged roles. Logout revokes the session server-side. If offline, lock the client immediately, show revocation pending and block account switching until confirmed. Fail closed on session store outage.
- Future native apps use the system browser with code plus PKCE, a separately registered client, OS-protected credential storage and audience-scoped short-lived access tokens. Do not embed client secrets or reuse cookie endpoints as bearer endpoints. Resolve the same actor and policy at Flask. Approve native authentication separately.

## Shared devices and concurrent authorization

Local mode belongs to a browser profile, not the last signed-in person. Keep the legacy journal, field drafts, photos, token state and XP in the original local origin. Never enumerate, upload, claim, clear or display these from account mode. A shared browser profile is not a confidentiality boundary. Warn users to use separate OS/browser profiles for separate local journals. Offer shared-device mode with no persistent account drafts or background sync. Use a separate HTTPS origin for account mode with the same frontend in account-only configuration. Transfer by explicit file selection and preview only. No automatic cross-origin bridge.

Account views, in-flight requests and queues carry the principal, session generation and workspace ID. Require a non-secret context identifier bound to the current session on private requests in addition to the cookie. A cookie replaced by tab B must never authorize tab A's buffered command as B. Reject a context mismatch before lookup. Keep private projections in memory, bypass caches and service workers, and partition any future durable queues by account and workspace. Do not enable durable account queues in the first pilot.

On switch, expiry or logout, fence new work, invalidate the UI generation, abort requests, remove private views and object URLs, notify other tabs without payloads, then require a fresh server context. Ignore old responses even if the user signs back in. Hide views on pagehide and lock on restored pages or focus until revalidated. Tab notifications are best effort. A suspended tab must never rely on them for authorization. Require explicit disposition of unsent work before voluntary switch. Forced expiry can lose memory-only work. Never replay A's work under B.

### Transaction ordering

1. Resolve the candidate session, validate request syntax and CSRF, then begin the transaction. Preliminary checks never authorize a commit.
2. Lock stable principal and authorization-scope guard rows in sorted ID order, then session, membership, qualification and assignment rows, operation key, observation, consent, evidence IDs, review head and ledger, in that order. Sort within each class. Use shared locks on authorization guards for use and exclusive locks for revocation. Every change to authority, including insertion of a denial or removal of a grant, must take the corresponding guard first. Pre-provision guards and deny absent guards. Never rely on locking a missing row. See [PostgreSQL row locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).
3. Re-read active principal, session generation, expiry, scope and object permissions after waits. Revalidate expiry with server wall time immediately before the protected statement. A revoker increments the relevant generation and invalidates sessions or grants in the same transaction. Global suspension fences every session. A use holding the guard first may commit before revocation completes. If revocation wins, the waiting operation fails even if it passed middleware. Acknowledge revocation only after commit. Never silently renew an expired transaction.
4. Reauthorize reads, queued jobs and each bounded media delivery at release. A queued job never inherits the enqueuer's session authority. Cancel future chunks on revocation. Bytes already delivered cannot be recalled. Retry serialization failures from the beginning with fresh authority and the same command ID.

## Authorization matrix

Deny by default. Evaluate actor, action, scoped resource, relationship, current grant, version and sensitivity on every access. An account can hold multiple roles. A role never grants rights outside its assignment.

| Actor | Allowed | Explicit limits |
|---|---|---|
| Local visitor | Local journal and public assets | No private service access |
| Owner | Create, read, correct, restrict, attach and request review of own records | Cannot grant a review, change ownership or issue XP |
| Assigned reviewer | Read consented projection and sanitized evidence, append reasoned decisions | Active scope and credentials required. No self-review, raw location, exports or award control |
| Assignment coordinator | Assign within approved project scope from eligible reviewers | Cannot qualify, appoint self, expand consent or inspect private media |
| Credential administrator | Validate qualifications, expire grants and suspend access with audit | No routine evidence, location, science or reward access |
| Worker | One named duty such as media inspection or ledger reconciliation | No interactive login, user impersonation or unrestricted cross-purpose reads |

A credential administrator verifies professional or community competence against a documented protocol and records issuer, evidence reference, method, taxonomic and geographic scope, organization, expiry and revocation. Blank or unknown scope grants nothing. A separate authorized coordinator checks eligibility and conflict declarations before assignment. Neither may certify their own eligibility. A project owner cannot appoint their own verifier. Require an independent coordinator for small teams or leave the record pending.

Deny reviewers who own, submitted, collected or contributed evidence to the record, have a declared conflict or direct stake in the award, or lack a current qualification for every required dimension. Unresolved institutional or supervisory conflicts require independent adjudication before access. Require explicit owner opt-in binding named reviewer, purpose, protocol, observation revision, selected evidence generations, allowed fields and expiry. An initial review request only permits matching against minimal non-sensitive criteria. Assignment remains inactive until owner confirmation. No implicit exact location, raw file, contact detail, export, model training or onward sharing. Rematching needs new consent.

Recheck eligibility, assignment version, conflicts and consent at read, media delivery and decision time. Revocation, expiry or source change closes access and invalidates open assignments. Historical decisions keep minimized provenance. Flag compromised past decisions for independent reassessment and suspend affected eligibility pending resolution.

## Persistence model and concurrency

Proposed additions below are logical names, not migrations.

| Entity | Invariants |
|---|---|
| principals, identities, sessions, grants | Unique issuer/subject, revocable sessions and expiring scoped grants. Separate PII from observation IDs. |
| observations | Add owner UUID FK, required client key for new records, positive bigint revision, lifecycle and creation schema version. Keep actual geometry separate from access scope. Unique owner UUID and client key. |
| evidence_assets, evidence_links | Owner, opaque storage ID, state, measured type and size, derivative lineage, capture claims, processing version, object version and inspection outcome. Unique live attachment per asset in first release. |
| consent_events, audit_events | Actor, action, object, purpose, policy, revision, outcome and server time. No historical coordinates, request bodies, tokens or raw notes. |
| review_assignments, review_inputs | Bind reviewer and authorized evidence set to an observation revision and protocol. Append decisions, never replace history. |
| operation_receipts, outbox | Actor, operation, client operation ID, resource, result revision and state. Unique operation key. Never cache a sensitive response. |
| reward_adjustments | Reference the original positive grant and invalidating decision. Unique reversal per grant. Preserve the existing positive ledger constraint. |

**Create.** Validate the entire command and normalize per version before comparison. Resolve owner from the session. Within one SQLAlchemy transaction, lock active authorization, attempt unique insertion, then on collision lock the winner and compare all normalized fields and ordered evidence IDs. Identical create at unchanged revision returns the existing ID. Different payload returns conflict. After any mutation or withdrawal permanently retire that create key for writes. Return a reconciliation conflict even for the old original request. This deliberately avoids retaining obsolete exact coordinates in replay receipts. Keep a minimal key tombstone subject to approved retention. Never recreate from stale retries.

**Mutate.** Use PostgreSQL READ COMMITTED with the lock order above. Require the target representation validator and the relevant domain revisions in the [contracts](SPRINT-02-0-CONTRACTS.md). Recheck owner, authorization, lifecycle, privacy and evidence under lock. Require one affected row for a conditional update. Commit links, receipt, audit event and outbox together. Roll back on failure. Preserve competing versions for explicit resolution. Privacy restrictions also require the independent recovery protocol below.

**Workers.** Claim outbox rows in a short transaction, release locks before I/O, recheck current permissions and revision at delivery, deduplicate by event ID. Retry with backoff and quarantine repeated failures. Evidence never becomes readable from a queue event alone. Keep third-party publication disabled.

## Evidence and privacy

1. Reserve an owner-bound upload ID with expiry. Stream into private quarantine under a server-selected object key. No client filesystem paths or remote URLs. Bound bytes, dimensions, decoding resources and per-user totals. Fail closed if inspection is unavailable.
2. Decode and re-encode allowed images in isolation. Strip metadata and inspect output. Retain only the sanitized derivative in the initial pilot. Record source type, uploader, server receipt time, claimed capture time, parent ID, processing version, immutable storage generation and server-verified storage checksum. Use platform integrity facilities. A matching checksum proves byte continuity only. A browser JPEG is a derivative, never an authenticated original.
3. Enforce the following state machine using conditional transitions, one immutable object generation per reservation and a monotonically increasing state version. Never reuse a deleted object key.
4. Serve only linked, validated derivatives through an authorized Flask handler with private no-store responses. Never expose storage paths. No worker may clean browser data.
5. Default to hidden and owner-only. Approximate initially stores no geometry. Explain this before import. Only exact accepts a WGS84 point in longitude, latitude order. Require current explicit consent for the point. No exact geometry in reviewer responses. Restriction clears the point, revokes grants to old projections, invalidates derived views, review inputs and queued exports, and increments revision atomically. Restoration requires a fresh user-supplied point and consent.
6. Reauthorize reads, media and downloads at delivery. Apply visibility before spatial filtering, counts or pagination. Disable shared caches, geography-based search and reusable downloads initially. Do not log sensitive query strings. Warn about visible landmarks, free-text locations and names. Do not claim metadata removal provides anonymity. Restrict backup access, set a retention limit and replay withdrawals before any restored copy becomes readable.

### Evidence across two stores

| Transition | Durable guard and interruption behavior |
|---|---|
| reserved → uploading → quarantined | Commit a scoped reservation and lease before streaming to a private temporary key. After durable write, verify generation and length, then record the generation conditionally. A crash before metadata commit leaves an inaccessible orphan. Reconcile by reservation and generation, never infer an attachment. |
| quarantined → inspecting → ready or rejected | Claim a bounded lease. Inspect outside the transaction. Verify immutable sanitized output before recording ready. Resume expired leases by version. Delete rejected temporary bytes only through the cleanup protocol. |
| ready → linked | Lock the asset and observation. Require owner, version, confirmed generation, unexpired reservation and no other link. Commit link, revision and receipt together. Rollback leaves ready. Lost response requires receipt lookup. A link owns its lifetime independently of upload expiry. |
| linked → held or missing | Detach under lock into a retention hold. A missing or mismatched object immediately blocks delivery and dependent review. Reconcile from verified copies or require explicit replacement as a new asset. Never silently decrement the evidence list. |
| expired unlinked, rejected or released hold → deleting → deleted | After grace period, lock and recheck all live links, leases, legal holds and pending receipts. Atomically fence attachment with deleting and enqueue generation-specific deletion. A worker checks the fence before external deletion. Retry the same generation after a crash. Mark deleted only on confirmed deletion or verified absence. A different generation or unexpected reference requires manual quarantine. |

Reconcile files with no metadata against the durable reservation inventory after the grace interval. Unknown ownership, ambiguous commit or unavailable inventory means quarantine, never deletion. A concurrent attach wins the lock and prevents cleanup, or deletion wins and the attach must fail. No multi-store atomicity is assumed.

### Independently recoverable privacy history

A PostgreSQL outbox alone can disappear with the restored database. Maintain a separate append-only restriction journal in an independent failure domain with separate restore credentials, replicated retention and monotonic sequence checkpoints. Store only stable observation and owner references, event ID, action, restriction level, server time and revision floor. No coordinates, notes, evidence bytes or credentials. Retain events and tombstones past every usable backup, replica, export queue and recovery window. Require a documented maximum backup age before enabling writes.

1. Protect the gap before independent append. Require a separately durable, per-operation recovery marker before admitting the fence transaction. No marker service means no accepted operation, freeze affected delivery and surface an unconfirmed request. An unresolved marker on restore suppresses the object even if the primary lost its fence. Create markers after initial authorization, recheck authority and preconditions under lock, and resolve rejected attempts separately with proof of noncommit. Never silently expire a marker or use it as permission to delete.
2. Authorize and conditionally install a persistent deny fence and operation intent under lock. Immediately suppress delivery and expansion, invalidate old consents and stop queued exports. Commit the fence before external I/O. Never report final success yet.
3. Append the restrictive intent idempotently to the independent journal and obtain its durable sequence. Recheck the fence and finalize the restriction, point removal or withdrawal, revision and receipt in PostgreSQL. A durable restrictive intent survives session expiry. An internal worker may only complete that already authorized restriction. It cannot widen access. Acknowledge only after both durable writes. On failure keep the deny fence, show pending and reconcile by event ID.
4. Restore into isolation. Disable delivery, revoke sessions, discard old consent capabilities and pause jobs. Independently obtain the latest trusted high-water mark and replay all relevant history, including unresolved markers, before any read. Deduplicate event IDs, apply the most restrictive floor and give withdrawal precedence over older rows and imports. Rebuild projections, purge obsolete geometry and reconcile media, caches and pending operations. Never restore broader permission from a backup. Require fresh consent to expand after recovery.
5. Missing history, sequence gaps, an unverifiable checkpoint or a concurrent restore-tail change blocks reopening. Fence writes during final catch-up, compare applied and independent checkpoints, verify synthetic canaries and require recorded operator approval. Rehearse restoration with the primary database and its outbox both lost.

## Scientific decisions and future scale

[Readiness](../terra_foundation/validation.py) can request evidence or queue review. It cannot verify a species. Review requires a qualified independent human, a rationale, a current assignment, consent and valid evidence. A model suggestion is a labeled assertion. Any material revision invalidates pending decisions and requires reassessment. Preserve past decision metadata with access restrictions. A privacy restriction must succeed even if downstream review or XP processing is unavailable.

[Reward policy](../terra_foundation/reward_policy.py) is downstream only. Keep issuance off until reversal tests pass. Under the observation lock validate the latest eligible review and current revision. Preserve the composite review FK and one award per observation and policy. Mark a superseded award ineligible immediately and append a compensating adjustment exactly once. A later re-verification requires explicit reinstatement policy. No automatic second grant, local XP import or economic value.

For future professional work, model a sampling event with protocol version, effort, units, time interval and uncertainty. Link observations to events and typed spatial units such as plot, site, watershed and landscape, with versioned geometry and effective dates. Use explicit membership links for overlapping regions. Keep taxonomic assertions, measurements, evidence and decisions separate. A verified organism record does not verify a site trend. Aggregate claims need their own input revision list, method, coverage, uncertainty, reviewer scope and retraction propagation. Require disclosure review for sparse cells and sensitive taxa before releasing aggregates. Never derive a public location from hidden evidence.
