# TERRA Sprint 02.0 | Architecture review

**Proposed design. No implementation or exposure approved.** Baseline [v0.1.0](https://github.com/Serpentguts/TERRA/tree/v0.1.0) at `d73133ba19fb37254ef74f5db34777d8d516b075`. Start here, then review the [threat model](SPRINT-02-0-THREAT-MODEL.md) and [contracts, import plan and delivery gates](SPRINT-02-0-CONTRACTS.md).

## Decision requested

Keep local use account-free. Add an optional private workspace in the same Flask application. Start with individual observations and sanitized evidence. Defer team sharing, public discovery, original-file custody, mobile clients and any external publication until each has a separate review. Retain PostgreSQL, PostGIS, SQLAlchemy Core, Alembic and the existing JavaScript frontend. No new dependencies in this plan. No wallets, blockchain, transferable rewards, custom cryptography or application-managed signing keys.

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

One deployable app and one database transaction boundary. A worker can initially be a separate Flask CLI process with its own restricted credentials. Keep media outside the public asset root behind an adapter. Start with private durable storage in a controlled environment. Choose hosting, backup and retention before a pilot. No upstream network calls inside a database transaction. No third-party request is implied by saving.

## Identity and session lifecycle

- Local profile, display name, browser ID, email and iNaturalist token never establish server identity. Use a managed OpenID Connect provider. Flask handles authorization code exchange with PKCE, exact callback allowlisting, one-time state and nonce bound to the login session. Require validated issuer, audience, expiry and provider signature via a reviewed provider integration. Reject unexpected issuers and replay. Never implement token validation primitives. If a supported integration cannot meet the dependency constraints, keep login disabled pending review.
- Map unique (issuer, subject) to an internal immutable UUID. No email-based account merging. Require recent reauthentication for linking, privacy expansion, privileged changes and recovery. Recovery revokes active sessions and triggers an audit event. Suspend access immediately on account disablement.
- Use opaque server-side sessions in PostgreSQL. Browser receives only a host-bound Secure, HttpOnly, SameSite=Lax cookie with Path=/ and no Domain. Rotate on login and privilege changes. Proposed limits are 30 minutes idle and 12 hours absolute. Require provider MFA for privileged roles. Logout invalidates the session and clears account projections and pending network work, preserving local-only records. Fail closed on session store outage.
- Future native apps use the system browser with code plus PKCE, a separately registered client, OS-protected credential storage and audience-scoped short-lived access tokens. Do not embed client secrets or reuse cookie endpoints as bearer endpoints. Resolve the same actor and policy at Flask. Approve native authentication separately.

## Authorization matrix

Deny by default. Evaluate actor, action, scoped resource, relationship, current grant, version and sensitivity on every access. An account can hold multiple roles. A role never grants rights outside its assignment.

| Actor | Allowed | Explicit limits |
|---|---|---|
| Local visitor | Local journal and public assets | No private service access |
| Owner | Create, read, correct, restrict, attach and request review of own records | Cannot grant a review, change ownership or issue XP |
| Assigned reviewer | Read consented projection and sanitized evidence, append reasoned decisions | Active scope and credentials required. No self-review, raw location, exports or award control |
| Project steward, future | Manage scoped assignments and membership | No automatic observation access or self-granted reviewer qualifications |
| Credential administrator | Validate qualifications, expire grants and suspend access with audit | No routine evidence, location, science or reward access |
| Worker | One named duty such as media inspection or ledger reconciliation | No interactive login, user impersonation or unrestricted cross-purpose reads |

Bind grants to organization, project, method, taxonomic scope, geography where consented, validity interval and issuing authority. Blank scope grants nothing. Recheck qualification and assignment inside every decision transaction. Serialize revocation against use with shared grant-row locks before observation locks. Revocation prevents future reads and queued delivery. Existing downloads cannot be recalled. Administrative exceptions require separate policy and audit before enablement.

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

**Mutate.** Use PostgreSQL READ COMMITTED with conditional updates and explicit row locks. Lock grants, observations in UUID order, assets in UUID order, then review and ledger rows. Revalidate actor, lifecycle, privacy, evidence and If-Match under lock. Update with expected revision and owner predicates, require one affected row, increment once. Commit links, receipt, audit event and outbox together. Roll back on any failure. Retry deadlocks only with bounded attempts and the same operation ID. On uncertain commit reconcile by operation ID before retry. No automatic last-writer-wins. Resolve conflicts with two preserved versions and explicit user choice.

**Workers.** Claim outbox rows in a short transaction, release locks before I/O, recheck current permissions and revision at delivery, deduplicate by event ID. Retry with backoff and quarantine repeated failures. Evidence never becomes readable from a queue event alone. Keep third-party publication disabled.

## Evidence and privacy

1. Reserve an owner-bound upload ID with expiry. Stream into private quarantine under a server-selected object key. No client filesystem paths or remote URLs. Bound bytes, dimensions, decoding resources and per-user totals. Fail closed if inspection is unavailable.
2. Decode and re-encode allowed images in isolation. Strip metadata and inspect output. Retain only the sanitized derivative in the initial pilot. Record source type, uploader, server receipt time, claimed capture time, parent ID, processing version, immutable storage generation and server-verified storage checksum. Use platform integrity facilities. A matching checksum proves byte continuity only. A browser JPEG is a derivative, never an authenticated original.
3. Advance reserved → quarantined → ready or rejected. Bind ready objects in the observation transaction. Cross-owner, expired, already consumed, changed or missing assets abort the entire operation. Verify stored generation before reads and reviews. Quarantine mismatches, suspend dependent verification and reconcile awards. Only validated field notes and sanitized photos in the first pilot. Defer audio until a safe pipeline exists.
4. Serve evidence through an authorized Flask handler with private no-store responses. Never expose object paths. Reconcile abandoned reservations only after expiry, a grace period, a second transactional reference check and a recoverable retention policy. No cleanup of browser data.
5. Default to hidden and owner-only. Approximate initially stores no geometry. Explain this before import. Only exact accepts a WGS84 point in longitude, latitude order. Require current explicit consent for the point. No exact geometry in reviewer responses. Restriction clears the point, revokes grants to old projections, invalidates derived views, review inputs and queued exports, and increments revision atomically. Restoration requires a fresh user-supplied point and consent.
6. Reauthorize reads, media and downloads at delivery. Apply visibility before spatial filtering, counts or pagination. Disable shared caches, geography-based search and reusable downloads initially. Do not log sensitive query strings. Warn about visible landmarks, free-text locations and names. Do not claim metadata removal provides anonymity. Restrict backup access, set a retention limit and replay withdrawals before any restored copy becomes readable.

## Scientific decisions and future scale

[Readiness](../terra_foundation/validation.py) can request evidence or queue review. It cannot verify a species. Review requires a qualified independent human, a rationale, a current assignment, consent and valid evidence. A model suggestion is a labeled assertion. Any material revision invalidates pending decisions and requires reassessment. Preserve past decision metadata with access restrictions. A privacy restriction must succeed even if downstream review or XP processing is unavailable.

[Reward policy](../terra_foundation/reward_policy.py) is downstream only. Keep issuance off until reversal tests pass. Under the observation lock validate the latest eligible review and current revision. Preserve the composite review FK and one award per observation and policy. Mark a superseded award ineligible immediately and append a compensating adjustment exactly once. A later re-verification requires explicit reinstatement policy. No automatic second grant, local XP import or economic value.

For future professional work, model a sampling event with protocol version, effort, units, time interval and uncertainty. Link observations to events and typed spatial units such as plot, site, watershed and landscape, with versioned geometry and effective dates. Use explicit membership links for overlapping regions. Keep taxonomic assertions, measurements, evidence and decisions separate. A verified organism record does not verify a site trend. Aggregate claims need their own input revision list, method, coverage, uncertainty, reviewer scope and retraction propagation. Require disclosure review for sparse cells and sensitive taxa before releasing aggregates. Never derive a public location from hidden evidence.
