# Sprint 02.0 | Proposed contracts, migration and acceptance

[Architecture](SPRINT-02-0-ARCHITECTURE.md) · [Threat model](SPRINT-02-0-THREAT-MODEL.md)

**Design examples only.** No routes, migrations, feature flags or dependency changes are part of this increment. All account capabilities start disabled. Each roadmap stage needs separate authorization. Nothing here authorizes production exposure.

## HTTP conventions

Use the same Flask origin and a versioned /api/v1 namespace. Paths below are relative to that namespace. Keep the existing local UI functional when the server, provider or database is unavailable.

- Require an authenticated session for private operations and the browser protections in the threat model. Never accept owner, reviewer identity, verification result on observation writes, storage path or XP from a client. Reject unknown fields, duplicate keys, nonfinite values, unrecognized versions and ambiguous nulls.
- Use UTF-8 JSON except for upload content. Proposed initial limits are 32 KiB JSON, six photo assets per observation, 8 MiB per file, 20 megapixels per decoded image and pages of 25 with a maximum of 100. Limit field notes to 2,000 characters, group to 40 and name to 120. Bound compressed and expanded sizes. Validate aggregate account quotas independently. Calibrate before rollout.
- Use opaque UUIDs for resources and client-generated stable operation IDs. Require Idempotency-Key on domain commands. For create it equals client_id. Other keys are scoped by owner or actor, operation and resource. For mutations of existing observations require a strong If-Match value from the authorized resource, for example `"obs-7"`. Read authorization precedes precondition errors. Never use timestamps as versions.
- Return Cache-Control no-store on private responses. Recheck visibility before every replay. An exact replay of a committed command may return its minimal non-sensitive receipt if still authorized. Different command under the same key returns 409. Retired create keys always return 409 after the record changes. A receipt lookup returns ID and result revision only. It cannot authorize reading old data. Retain no historical coordinate or text copy for replay. Where identical replay cannot be proved, return 409 and require reconciliation.
- Example error envelope is `{"error":{"code":"revision_conflict","request_id":"req_42","retryable":false}}`. 400 malformed, 401 missing session, 403 denied action or CSRF, 404 absent or inaccessible object, 409 key or lifecycle conflict, 412 stale revision, 413 too large, 415 unsupported content, 422 field validation, 428 missing precondition, 429 rate limit with Retry-After, 503 unavailable dependency. No raw exception, credential, hidden field or foreign ID. Retry only explicitly transient outcomes with the same command ID and bounded backoff.

## Proposed interface

| Method and path | Inputs and access | Successful result |
|---|---|---|
| GET /session | Current session only | 200 actor alias, active roles and session-bound CSRF token, never provider tokens |
| POST /session/logout | Cookie and CSRF, no domain key | 204 invalidate session and cancel account work |
| POST /evidence | Owner, declared kind, media type and length | 201 reservation ID, expiry and size limit |
| PUT /evidence/{id}/content | Owner, reservation and bounded byte stream | 202 processing. Reject replacement after consumption. Reconcile uncertain upload via status |
| GET /evidence/{id} | Owner or authorized reviewer for linked evidence | 200 permitted status and derivative metadata. Pending visible only to owner |
| GET /evidence/{id}/content | Current access to inspected derivative | 200 authorized stream, no storage URL |
| POST /location-consents | Reauthenticated owner, explicit exact-location confirmation, purpose, client key or authorized observation ID and revision. No coordinates in the receipt | 201 single-use reference with proposed five-minute expiry. Invalidate on logout, restriction or account change |
| POST /observations | Owner, normalized draft and ordered ready evidence IDs | 201 ID and ETag. Exact unchanged replay 200 same ID. No partial links |
| GET /observations and GET /observations/{id} | Owner only in first pilot, opaque cursor bound to actor and filters | 200 minimized page or current record with ETag |
| PATCH /observations/{id} | Owner and If-Match. Explicit replacement of allowed text, date or evidence list only | 200 new revision. Invalidate old review eligibility atomically |
| PUT /observations/{id}/privacy | Owner and If-Match. Complete desired privacy state and fresh consent for expansion | 200 updated projection and ETag. Restriction purges exact geometry |
| POST /observations/{id}/withdrawals | Owner and If-Match | 200 restricted tombstone and receipt. Revoke delivery immediately. Physical erasure follows reviewed policy |
| POST /observations/{id}/review-requests | Owner and If-Match, evidence selection, purpose and protocol | 201 immutable review input linked to resulting revision, or 422 missing evidence |
| GET /assignments/{id} | Active assigned independent reviewer | 200 redacted input with observation revision, protocol, evidence IDs and assignment version |
| POST /observations/{id}/reviews | Assigned reviewer, If-Match, assignment ID and version, status, rationale and input ID | 201 append-only decision and receipt. Serialize decisions, close the assignment and reject stale inputs |
| GET /operations/{id} | Same actor and operation scope | 200 authorized receipt summary or 404. No payload replay |

No public ledger mutation, role grant, bulk exact export or third-party publication endpoint. Define provider login paths only after identity integration review. No generic field patch for ownership, visibility, decisions or rewards.

### Revision and replay rules

Treat an observation ETag as a version of the owner representation. Do not share it across different projections. An assignment returns the source revision as a separate precondition token for the observation review command. A decision appends to the review history, advances the decision sequence and closes the matching assignment. It does not silently modify the observed facts. Reject a second distinct decision for a closed assignment. Reopening requires a new assignment and a superseding decision trail.

A staged asset may expire before the first commit. Check for an existing authorized operation result before attempting to claim the same assets or spend consent again. A changed or retired payload never reuses the old authority. Disconnected clients may queue private work locally but must not replay exact-location commands unattended. Ask for fresh confirmation if the receipt cannot establish a successful prior commit. When an owner restricts location offline, make the restriction effective locally at once and show the outstanding server state. On reconnect, reconcile any in-flight operation before the restriction and block other uploads until that restriction succeeds.

### Example private create and conflict

```http
POST /api/v1/observations
Content-Type: application/json
Idempotency-Key: 3c3bb1ac-88cb-4247-b412-115c16d663af
X-CSRF-Token: <session-bound value>

{
  "client_id": "3c3bb1ac-88cb-4247-b412-115c16d663af",
  "observed_on": "2026-06-14",
  "organism_group": "plant",
  "organism_name": "Unknown grass",
  "notes": "Seed heads present",
  "privacy": "hidden",
  "location": null,
  "evidence_ids": []
}
```

A private observation can exist without review-ready evidence. Respond 201 with `{"id":"b18898bd-f88f-4b09-b06d-d8eb54f02c77","revision":1}` and ETag `"obs-1"`. A retry changing notes or privacy with the same key returns 409 and leaves the row untouched. Resolve a lost reply through the operation receipt. Never issue a replacement create key simply because a response was lost.

Normalize once at the server using a versioned rule set. Require a real ISO calendar date no later than the agreed observation day, canonical group enum, nonblank trimmed name, normalized line endings and preserved note text. Compare typed values including ordered distinct evidence IDs, consent scope and actual coordinates. Reject excess coordinate precision rather than collapsing different points into one key. Proposed WGS84 maximum is five fractional digits. Preserve the original device timezone and uncertainty as separately reviewed provenance when available. Never infer them from the server.

### Example privacy transition

An owner reading revision 7 sends `PUT /observations/{id}/privacy` with If-Match `"obs-7"`, a new operation ID and `{"privacy":"hidden","location":null}`. Commit revision 8 with no point or region. An offline edit based on 7 returns 412. The client keeps local text separately, fetches the current authorized projection, displays a conflict, and asks the user to discard or reapply selected text against 8. Never copy stale coordinates or privacy into this resolution. Do not overwrite a locally pending restriction with a less restrictive server projection.

Exact mode requires a new point such as `{"space":"terra-geo-v1","kind":"point","x":12.5,"y":45.0}` and a single-use server-issued consent reference bound to the actor, operation, purpose and intended precision. Enforce longitude [-180,180] and latitude [-90,90]. Consume consent with the write. For creation bind consent to the client key. For updates bind it to the resource and revision. Hidden and initial approximate mode require null location. A point must never be quietly discarded or rounded into consent. Show the proposed loss of approximate geometry before confirmation.

## Safe browser migration

**Import is an explicit copy.** Leave the original journal, projects, drafts, account-independent profile, local XP and backups available. No import on login, app startup, database upgrade, reconnect or account change.

| Source | Proposed handling |
|---|---|
| terra.observations.v1 and legacy six-field JSON | Read using existing validators. Map type, name, date, notes and privacy. Preserve unknown optional data locally and report omitted fields. Reject ambiguous or invalid records individually. |
| terra-geo-v1 and terra-local-grid-v1 | Preview hidden by default. Exact WGS84 requires per-record consent. Never convert a schematic location. Offer explicit import without geometry or skip. Approximate geography stays local pending a region schema. |
| terra-photos IndexedDB | Enumerate up to six viewing copies in order. Label as re-encoded derivatives. Exclude thumbnails as independent evidence. Confirm counts and warn if originals are unavailable. |
| terra-field sessions, drafts and pending photo receipts | Resolve locally first. Exclude incomplete, stale, discarded and conflicted work. Do not upload raw GPS-bearing drafts. |
| Trash, profiles, projects, XP, publication receipts and tokens | Exclude. Never restore deleted records from an old import queue. Project membership needs a future explicit mapping. |

1. **Inventory offline.** Offer a validated JSON export and separate preservation of photographs. Explain that JSON alone cannot restore photos. Show selected account, total records, missing views, exclusions, redactions and estimated upload size before any private network action. A new origin cannot read the old origin's storage. Use an explicit user-mediated export and selection flow for that case. No silent cross-origin transfer.
2. **Plan.** Bind a resumable manifest to the account, source namespace and local record identity. Persist a stable per-record client UUID and operation IDs before sending. Store only minimal progress and local references. If progress cannot be persisted, stop before uploading. Separate account namespaces. Never match records by name alone.
3. **Confirm.** Re-read local content, deletion state, privacy, evidence count and source revision if available. For unversioned data compare the complete approved in-memory snapshot. On restart require fresh confirmation for unsent content. On change stop the affected item. Suppress exact uploads when consent expires.
4. **Stage and commit.** Upload selected derivatives, verify readiness and bind all required assets with the observation in one transaction. A missing or rejected selected view blocks that record. Explicitly revising a plan to omit evidence requires renewed approval. Retry lost responses by receipt, never by guessing completion.
5. **Reconcile.** Compare authorized server IDs, revisions, privacy, evidence counts and lineage to the manifest. Show confirmed, pending, skipped, rejected and conflict totals whose sum equals the input count. Account switches pause work. Reconnect checks the current principal and current local restrictions before any resend. For a restriction made during transit, suppress further disclosure and prioritize a versioned server restriction. Explain pending risk until acknowledged.
6. **Recover.** Cancel stops future sends. Previously committed copies require explicit withdrawal. Never purge local data on success or failure. If the manifest is lost, reconcile server receipts first and require human review of ambiguous matches. Restore tests must include quota exhaustion, interruption, duplicate imports, account switching and competing tabs.

## Incremental delivery and blocking acceptance gates

| Stage | Smallest reviewable increment | Evidence required to exit |
|---|---|---|
| 02.0 | Review these documents only | Accept or revise identity provider approach, access matrix, pilot scope, retention, data stewardship, reviewer independence, incident ownership and threat controls |
| 02.1 | Isolated identity and policy fixtures, routes disabled | T01-T03, T10-T11. Two users, expired/revoked roles, CSRF, session fixation and foreign IDs denied across all projections. Existing proxies bounded or disabled |
| 02.2 | Additive Alembic schema and internal transaction commands | T04, T12. Empty and populated upgrades twice, drift and restore. Four parallel identical commands create one row. Changed privacy or coordinates conflict, stale updates never overwrite |
| 02.3 | Private evidence lifecycle and privacy policy behind test fixtures | T05-T07, T13. Six views survive interruption. Foreign, corrupt or changed evidence fails closed. Restriction during encoding or export prevents stale delivery. No exact canary in restricted outputs |
| 02.4 | Account-scoped browser adapter and import rehearsal with synthetic data | T01, T04, T07, T12. Dry run makes zero uploads. Resume after lost responses without duplicates. Legacy, quota, Trash, mixed privacy and cross-origin paths preserve source records |
| 02.5 | Independent science and policy simulations | T08-T09. No self-review, automated verification or XP from pending evidence. Revoke scope during review. Concurrent award and reversal events apply once each |
| 02.6 | Release readiness review only | Close high risks, document remaining owners and dates, rehearse backup restore and rollback, review provider controls and accessibility. Require explicit separate authorization before any real account pilot |

**Migration discipline.** Never edit 0001_foundation in place. Add nullable columns and new relations first. Backfill only verified identity mappings, quarantine unmatched and duplicate references, preserve counts and ownership, then validate constraints before enforcing non-null. Restrict runtime DB privileges. Separate app and migration credentials. Test existing client behavior against expanded schema. No destructive downgrade, extension deletion, automatic startup migration or silent legacy reassignment. Disable account operations on failure, preserve local mode and use reviewed forward repair or isolated restore.

**Regression floor.** Maintain all v0.1.0 behaviors and assertions. The reference run included 42 Python tests with five live PostGIS cases, 72 Node tests including the helper, 23 Chromium scripts and 28 nested integrity cases. Add negative and concurrency tests above that floor. Keep CI inventory synchronized with new scripts. Run Chromium sequentially without retries and verify the exact candidate in hosted CI. Use synthetic fixtures, default PostGIS search path, a deliberate application drift control, zero resource warnings and no external publication. Never count nested cases twice.

**Review artifacts.** For each stage supply source and target IDs, schema and contract delta, mapped threat IDs, negative test results, residual risks, rollback rehearsal and an explicit go/no-go decision. A green build cannot authorize public access.
