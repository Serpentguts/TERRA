# Sprint 02.0.1 | Proposed contracts, migration and acceptance

[Architecture](SPRINT-02-0-ARCHITECTURE.md) · [Threat model](SPRINT-02-0-THREAT-MODEL.md)

**Design examples only.** No routes, migrations, feature flags or dependency changes are part of this increment. All account capabilities start disabled. Each roadmap stage needs separate authorization. Nothing here authorizes production exposure.

## HTTP conventions

Use the account-only Flask origin and a versioned /api/v1 namespace. Paths below are relative to that namespace. Keep the separate local UI functional without login or any network service. No account cookie on the legacy local origin.

- Require an authenticated session for private operations and the browser protections in the threat model. Never accept owner, reviewer identity, verification result on observation writes, storage path or XP from a client. Reject unknown fields, duplicate keys, nonfinite values, unrecognized versions and ambiguous nulls.
- Use UTF-8 JSON except for upload content. Proposed initial limits are 32 KiB JSON, six photo assets per observation, 8 MiB per file, 20 megapixels per decoded image and pages of 25 with a maximum of 100. Limit field notes to 2,000 characters, group to 40 and name to 120. Bound compressed and expanded sizes. Validate aggregate account quotas independently. Calibrate before rollout.
- Require a stable UUID Idempotency-Key on each domain command and a session-bound workspace context identifier on private requests. For create, the key equals client_id. For other commands use a fresh key for each distinct intent. A new session may reconcile prior work only after authentication as the same principal in the same workspace.
- Return Cache-Control: private, no-store on private responses. Check current access before lookup, replay and precondition errors. An operation receipt cannot grant access to historical data.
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
| POST /location-consents | Reauthenticated owner confirms a canonical point, purpose and specific future command as described below | 201 opaque single-use reference with five-minute maximum lifetime |
| POST /observations | Owner, normalized draft and ordered ready evidence IDs | 201 ID and ETag. Exact unchanged replay 200 same ID. No partial links |
| GET /observations and GET /observations/{id} | Owner only in first pilot, opaque cursor bound to actor and filters | 200 minimized page or current record with ETag |
| PATCH /observations/{id} | Owner and observation If-Match. Exactly one command variant per request | 200 current owner projection and fresh ETag, or 202 pending restriction |
| PATCH /observations/{id} with command edit | Replace permitted text, date or evidence list only | Advance observation version once and invalidate dependent eligibility |
| PATCH /observations/{id} with command privacy | Complete desired state and fresh consent for expansion | Restricted geometry cleared before final success |
| PATCH /observations/{id} with command withdraw | Owner, terminal restrictive intent | 200 tombstone receipt after durable restriction protocol. Physical erasure follows policy |
| PATCH /observations/{id} with command request_review | Selected evidence, purpose and protocol | Create a matching request for the resulting observation revision. No reviewer access yet |
| PATCH /assignments/{id}/owner-consent | Owner, If-Match for the owner consent resource, named reviewer, assignment version, scope and expiry | Confirm or revoke this assignment only. GET on this same URI returns the proposed terms and its validator |
| GET /assignments/{id}/decision | Active independent reviewer with current consent | 200 authorized decision resource including pending state, redacted input, observation revision, assignment version, scientific revision and its own ETag |
| PATCH /assignments/{id}/decision | If-Match for this decision resource plus all three expected versions, input ID, outcome and rationale | 200 append a decision exactly once, close assignment and issue a minimal receipt |
| GET /operations/{id} | Same principal and workspace. Path ID equals original Idempotency-Key | 200 minimized state or 404 where absent or unauthorized. No payload replay |

No public ledger mutation, role grant, bulk exact export or third-party publication endpoint. Define provider login paths only after identity integration review. No generic field patch for ownership, visibility, decisions or rewards.

### Revision and replay rules

**HTTP validators.** A strong ETag belongs to the selected representation of the request target. Use one quoted strong If-Match from GET of the same URI and projection for each PATCH. Use a stable representation with a server-managed variant version. Never reuse an owner validator on a reviewer resource, or a parent validator on a child endpoint. Missing header returns 428, malformed syntax returns 400, weak or nonmatching tags fail with 412. This command profile excludes wildcard and multiple tags with 400. New resource POSTs use operation keys rather than a parent If-Match. See [RFC 9110 §13.1.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1).

| Counter | Advances when | Binding |
|---|---|---|
| Observation O | Owner edit, link change, privacy, withdrawal or review request commits | Owner projection excludes decision history. Each accepted mutation advances O once. A pending restriction fences writes independently. |
| Assignment A | Terms, reviewer, consent state or assignment lifecycle changes | Reassignment or loss of consent invalidates the prior decision view. Owner consent representation includes every term it authorizes. |
| Science S | A decision, retraction or supersession is appended for this observation | Starts at zero. A decision does not rewrite observed facts or advance O. Rewards never advance O or S. |

Decision ETags cover O, A, S, input identity, authorized projection and representation version. Under the observation lock re-read all three counters and the active immutable input. Check authorization first, then the current validator, then body consistency. Stale validator returns 412. Contradictory expected counters under a current validator return 409. Changed permissions deny access before revealing a version. A successful decision advances S and closes A atomically. A second reviewer on the same S must refresh. Reopening needs fresh assignment and consent. Award eligibility checks that the latest decision still applies to current inputs. A source change invalidates eligibility without inventing a new decision.

### Operation identity, retention and recovery

- Unique key is (principal UUID, workspace UUID, operation UUID). IDs never cross account boundaries. Bind method, action, canonical target or create key, expected versions, normalized command, ordered assets and purpose. Reuse on another path or with changed intent returns 409 after access checks. No global receipt search. Apply ownership and workspace constraints even to operation lists and negative lookups.
- Reserve the unique operation under the authorization locks. Serialize duplicates by this key. Ordinary commands commit effects and receipt together. Long-running commands persist a pending reservation and fenced state before work. A competing caller sees 202 pending with a bounded Retry-After or the committed result. A failed transaction cannot publish a success receipt.
- Check prior results before evaluating consumed consent or stale command preconditions. Only a provably identical already-completed request can return a minimal existing result without performing a write. Compare against the current unchanged resource and safe operation metadata. After mutation, withdrawal, missing comparison data or an expired replay window, return 409 and use lookup. Do not retain superseded coordinates or notes for comparison. Never replay a consent capability.
- Proposed pilot retention is 90 days after terminal outcome for minimized receipts. Keep pending operations until reconciled. Compact terminal records into non-reusable key tombstones for the workspace lifetime and through the final backup and offline retry window. Include these in restore reconciliation. No indefinite offline write replay. If erasure removes the namespace, revoke its credentials and reject all old commands. Approve retention before real data.
- Lookup states are pending, committed, rejected or retired. Return action, operation ID and, only where still authorized, resource ID and committed revision. A retired key returns 200 retired without historical payload. A foreign or absent key returns the same 404. Rate-limit by principal and workspace. A missing lookup does not prove rollback.
- On timeout persist no new create key. Query the primary, never a lagging replica. Pending means poll with backoff. Committed means fetch current authorized state. Rejected means correct the command after user review. Retired, ambiguous or repeatedly missing means reconcile manually. Within the window, a still-authorized unchanged command can retry under the original key and uniqueness guard. Do not retry an expired exact authorization. After restore disable writes until missing operation ranges have been reconciled or fenced against replay.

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

An owner reading revision 7 sends PATCH /observations/{id} with If-Match `"obs-7"`, a new operation ID and `{"command":"privacy","privacy":"hidden","location":null}`. Use the independent restriction protocol in the architecture. Pending returns 202 and blocks disclosure. On completion revision 8 contains no geometry. An offline edit based on 7 returns 412. Keep local edits separate, fetch the authorized revision and ask which text to reapply. Never copy stale coordinates or relax a pending restriction.

### Exact-location transaction consent

1. Display the server-normalized values for confirmation. Accept only a WGS84 point such as `{"space":"terra-geo-v1","kind":"point","x":12.5,"y":45.0}`. Validate finite decimal longitude [-180,180] and latitude [-90,90]. Reject extra axes, ambiguous geometry, excess precision or duplicate fields. Normalize negative zero and equivalent decimals to signed integer units of 0.00001 degree without rounding. Bind coordinate space, axis order, point values and declared precision. A nearby point at the same precision is a different authorization.
2. Require an affirmative owner action after recent reauthentication. POST /location-consents carries its own operation key and the distinct intended write key, actor derived from session, workspace, session generation, purpose, destination, command variant, exact point, precision, scope and expiry. Bind the canonical intended write excluding only the subsequently issued consent handle. For create bind client_id and O=0 with required absence. For update bind observation UUID, current O and actual owner representation validator. Check ownership and expected O during issuance. Never accept a client assertion of identity or a general permission for future use. See [OWASP transaction authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).
3. Keep terms in restricted short-lived server staging inside the same PostgreSQL transaction domain as the observation, separate from the durable receipt. Require a demonstrated non-restorable staging configuration with no backup, replication or diagnostic copies of the point. If this cannot be guaranteed, disable exact consent issuance. Do not log, cache, export, back up or put the point or handle in URLs. Retain only a non-sensitive consent event after consumption or expiry. A lost staging entry requires fresh confirmation. Invalidate pending capabilities on session change, restriction, withdrawal, source mutation or restore. Enforce expiry at use even if cleanup lags.
4. Under authorization, operation, observation and consent locks, compare every term with the actual normalized write and current authority. Reject substitutions without updating geometry. Consume the one-use capability, commit the observation and receipt together. Rollback cannot spend the capability. An uncertain result uses operation lookup first. An exact duplicate proven committed may return a receipt without consuming anything again. A fresh write after expiry needs new confirmation.
5. Exact storage grants no permission to export, publish, train, share with reviewers or contact a tile provider. Hidden and initial approximate accept only null location. Restoring exact precision needs a newly supplied point and confirmation. Never infer a point from old media or history.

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
2. **Plan.** In the first pilot use an in-memory, account-bound manifest and a user-controlled local progress copy with minimal IDs only. On a shared device require explicit private storage for this copy or stop before upload. Do not store account queues in browser-global storage. Record the source namespace, local identity, intended workspace and stable operation IDs before sending. On resume require the same verified account, user-selected manifest and fresh preview. Treat manifest contents as untrusted. Never match by name alone.
3. **Confirm.** Re-read local content, deletion state, privacy, evidence count and source revision if available. For unversioned data compare the complete approved in-memory snapshot. On restart require fresh confirmation for unsent content. On change stop the affected item. Suppress exact uploads when consent expires.
4. **Stage and commit.** Upload selected derivatives, verify readiness and bind all required assets with the observation in one transaction. A missing or rejected selected view blocks that record. Explicitly revising a plan to omit evidence requires renewed approval. Retry lost responses by receipt, never by guessing completion.
5. **Reconcile.** Compare authorized server IDs, revisions, privacy, evidence counts and lineage to the manifest. Show confirmed, pending, skipped, rejected and conflict totals whose sum equals the input count. Account switches pause work. Reconnect checks the current principal and current local restrictions before any resend. For a restriction made during transit, suppress further disclosure and prioritize a versioned server restriction. Explain pending risk until acknowledged.
6. **Recover.** Cancel stops future sends. Previously committed copies require explicit withdrawal. Never purge local data on success or failure. If the manifest is lost, reconcile server receipts first and require human review of ambiguous matches. Restore tests must include quota exhaustion, interruption, duplicate imports, account switching and competing tabs.

## Incremental delivery and blocking acceptance gates

| Stage | Smallest reviewable increment | Evidence required to exit |
|---|---|---|
| 02.0.1 | Review these amended documents only | Accept or revise identity provider approach, access matrix, pilot scope, retention, data stewardship, reviewer independence, incident ownership and threat controls |
| 02.1 | Isolated identity and policy fixtures only, no public routes | T01-T03, T10-T11, T15, T17, T20, T22. Fake identity and clock, deterministic revocation, shared-device and role tests. No real credentials, account imports or upstream calls |
| 02.2 | Additive schema and internal transaction commands | T04, T12, T14-T16, T19, T21. Empty and populated upgrades twice, recovery rehearsal, conflicting and stale commands, validators and consent races |
| 02.3 | Private evidence lifecycle and privacy policy behind test fixtures | T05-T07, T13, T16, T18. Six views survive interruption. Generation-specific cleanup, orphan reconciliation and restore fences tested |
| 02.4 | Account-scoped browser adapter and synthetic import rehearsal | T01, T04, T07, T12, T17, T19. Dry run sends nothing. Account switch, interrupted import and lost receipts preserve sources |
| 02.5 | Independent science and policy simulations | T08-T09, T20-T21. Concurrent decisions, qualification revocation, supersession and single adjustment. No self-review or automatic verification |
| 02.6 | Release readiness review only | Close high risks, document remaining owners and dates, rehearse backup restore and rollback, review provider controls and accessibility. Require explicit separate authorization before any real account pilot |

**Migration discipline.** Never edit 0001_foundation in place. Add nullable columns and new relations first. Backfill only verified identity mappings, quarantine unmatched and duplicate references, preserve counts and ownership, then validate constraints before enforcing non-null. Restrict runtime DB privileges. Separate app and migration credentials. Test existing client behavior against expanded schema. No destructive downgrade, extension deletion, automatic startup migration or silent legacy reassignment. Disable account operations on failure, preserve local mode and use reviewed forward repair or isolated restore.

**Regression floor.** Maintain all v0.1.0 behaviors and assertions. The reference run included 42 Python tests with five live PostGIS cases, 72 Node tests including the helper, 23 Chromium scripts and 28 nested integrity cases. Add negative and concurrency tests above that floor. Keep CI inventory synchronized with new scripts. Run Chromium sequentially without retries and verify the exact candidate in hosted CI. Use synthetic fixtures, default PostGIS search path, a deliberate application drift control, zero resource warnings and no external publication. Never count nested cases twice.

**Review artifacts.** For each stage supply source and target IDs, schema and contract delta, mapped threat IDs, negative test results, residual risks, rollback rehearsal and an explicit go/no-go decision. A green build cannot authorize public access.

## Decision for isolated 02.1

**GO for isolated design validation after review approval.** Limit work to an isolated branch, mock provider, synthetic accounts and policy fixtures, fake clocks and disposable stores. Begin with A15, A17, A20 and A22. No production routes, real tokens, user data, public access, live imports, dependency installation or deployment authorized. A GO here does not clear the later stages.

**Open decisions before an account pilot**

| Owner | Decision and evidence needed |
|---|---|
| Identity and security | Provider, library approval, session limits and recovery assurance. Prove revocation ordering and origin isolation. |
| Privacy and operations | Independent journal platform, failure isolation, supported backup age, receipt and tombstone retention, restore objectives and consent staging exclusions. Demonstrate restore with no primary history. |
| Product and data stewardship | Shared-device warnings, explicit file transfer and disposition of unsent work. Approve precision, protected taxa and withdrawal policy. |
| Media operations | Durable storage provider, inspection limits, grace period and legal holds. Prove crash-safe cleanup with generation checks. |
| Science governance | Credential evidence, appointment authority, conflict escalation, review consent expiry and reversal policy. Test independent assignments in a small team. |
