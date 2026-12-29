# Sprint 02.3.3 | Transactional evidence associations

Independent review candidate based on v0.2.0-evidence.2 (4610e2c26b4fb4e4bb4f4c3c6d1e39689e7d4ec8).
No route, client, provider or real media. Use one shared Associations / Gate fixture per
disposable catalog. The authority, synthetic clock and generated SIM1 adapter are trusted test components.

## Entry conditions

cfe8f20 resolves LOW-A by specifying consecutive failed-image suppression. A,A,B,A incurs three
verification attempts. LOW-B has permanent processing rejection coverage with independently available
storage. The 14 processing tests passed before implementing membership. The fixed 180-tick windows,
cross-window bursts and processing allowances remain provisional. See SPRINT-02-3-2-2-PROCESSING.md.
LOW-01 remains open. The 90-day receipt window remains provisional.

## Transaction and trust boundaries

43022ad adds migration 0007_evidence_associations and the internal service. Authenticate with the
existing synthetic session, trusted origin, CSRF and scoped owner checks. Serialize the fixture
through one process lock, then use the existing database guard order and owner head lock.
A fresh role and session decision follows work. A separate synthetic evidence grant binds context,
action, expiry and recovery epoch. All gate work inside a SQL transaction is local memory only.
Do not substitute a remote service under SQL locks.

* PostgreSQL commits the observation, immutable revision, consent event ID, operation receipt,
  ordered snapshot, new claims, hold records, audit and invalidation event together. Database
  constraints enforce permanent asset and generation uniqueness, owner/workspace foreign keys,
  bounded distinct positions and deferred membership count. Append-only triggers reject mutation.
  Deployment would also require restricted database roles. The service enforces dense order,
  action semantics and valid transitions. Existing records and legacy scientific reviews stay
  separate. No review, provenance adjudication, reward decision or downstream grant follows linking.
* The service pins each derivative from a ready job and verifies metered bytes. It rejects transient
  sources, missing inventory, wrong ownership, mismatched generations, duplicate members, stale
  versions and reused claims. Only new links require remaining ready lifetime and original eligible
  acquisition epochs. Linked evidence uses current policy on each access. The job retains the source
  and transformation lineage in the simulator. Durable external lineage remains a production gate.
  The legacy observation command writer rejects managed records. Existing receipt lookup gives
  minimal historical references and never authorizes delivery.
* The owner submits the exact previous ordered set and an optional replacement list of up to six.
  Omission preserves membership on edit. Ready E1 becomes linked E2 then permanently held E3 on
  retraction. Reordering and adding require fresh confirmation even for a hidden record. Trusted
  confirmation binds normalized command, purpose, destination, principal, workspace, session
  context, operation, expected observation revision, both ordered sets, effective privacy and
  point, full checkpoint and dual five-minute expiry. A facts-only edit has no broader permission.
  Removal, withdrawal and precision reduction use explicit narrowing confirmation. Replacement
  requires two separately committed commands. Failed expansion leaves removal in force.
* The pending independent journal entry reserves operation identity and blocks access before
  database commit. Denials propagate through ancestry. Confirmed noncommit clears only that
  pending entry under writer exclusion, preserving advanced epochs and spent keys. Reload and
  reconfirm under a new operation after confirmed rejection. Never change keys on uncertainty.
  Exact current replay checks SQL and volatile comparison terms and can acknowledge a committed
  pending entry. An unresolved primary outcome, missing terms, or failed authority reconciliation
  must remain closed pending trusted operator reconciliation. Automatic proof of noncommit after
  loss of the writer, recovery release with pending entries and cross-system repair remain open.
* Two outstanding streams globally, one outstanding 1024-byte maximum chunk per stream.
  Each admission rereads the derivative under the processing budget and checks current membership,
  revision, session, grant, policy, dependencies, R and M. Advance by acknowledging the preceding
  nonce. Finish the final or abandoned stream explicitly with Gate.finish. A full policy vector
  change can conservatively interrupt unrelated streams. A lost response can strand a stream
  pending trusted cleanup. A processed chunk may already have left when a restriction wins next.
  Released copies cannot be recalled. No shared cache, URL or queued authorization.

## Local verification

Windows, generated fixtures and disposable PostGIS 16-3.4. Python unittest discovery with live DB
enabled and ResourceWarning always enabled passed 290/290 including 5 live PostGIS, 23 association
tests and two new processing tests. Zero resource warnings. All 265 baseline names retained.
JavaScript passed 94/94 and Chromium 23/23 in one sequential run, including 28/28 integrity
cases. The frontend run preceded internal service completion. No frontend or route changes.
An empty database and a populated 0006 catalog upgraded to head twice and passed alembic check, repeated
after discovery. The populated snapshot matched all rows in 17 existing tables including 8,500
spatial references, legacy evidence, scientific review, reward, identity, managed observation
and custody records. The new tables started empty. No destructive downgrade was tested or enabled.

Run test_associations with TERRA_RUN_DB_TESTS=1 and TERRA_DATABASE_URL set only to an isolated
migrated PostgreSQL test database. The tests insert permanent synthetic records. Barrier tests
exercise competing submissions through a shared gate. They make no claim about all schedules
or independent writers. Lost acknowledgement is injected between SQL success and gate completion.

## Review gates

Preserve every prior production requirement in the architecture, contracts, roadmap and threat
model. In particular require independent durable restriction history and witnesses, isolated restore
and dual release, fencing and repair drills, idempotency across deployed services, durable consent
and private lineage, bounded egress with cancellation, hold governance and deletion verification,
provider and credential review, shared device isolation, diagnostic privacy, real parser isolation
and resource enforcement. No distributed durability, real sanitization or production authorization
is demonstrated. No originals are collected. Local files remain under local custody.

## Acceptance register

M means model-level, P partial, D deferred. 20 M, 28 P, 4 D. Inherited rows retain the
02.3.2 gates. E07 remains partial pending broader interleavings, E35 now has an integrated
order-sensitive replay test. E40 and E42 remain partial. See the 52 specifications
in SPRINT-02-3-0-THREAT-MODEL.md and the corrective register in the planning documents.

| Case | Status | Evidence or remaining work | Gate |
|---|---|---|---|
| E01 | P | Owner and workspace negatives plus context rotation. External sessions pending | .3 |
| E02 | P | Strict SIM1 structure and clean output. Actual JPEG, preview and warning UI pending | .2 repeat |
| E03 | P | Scoped processing, fixed-window limits and reusable capacity. OS limits pending | .2 repeat |
| E04 | P | Corrupted linked bytes rejected, removal survives damage. Repair deferred | .3 |
| E05 | P | Adapter refusal, unknown outcomes and sixth transfer completion. Independent external writes pending | .2 repeat |
| E06 | P | Six views, lost acknowledgement and two replays. Manifest recovery deferred | .3 |
| E07 | P | Competing claims, reorder versus removal, duplicate and rollback. Wider race matrix pending | .3 |
| E08 | P | Omitted point, changed point, hidden transition and expiry. Full scheduling matrix pending | .3 |
| E09 | D | Authenticated browser switch | .5 |
| E10 | P | Hold precedence and disposal order. External deletion deferred | .4 |
| E11 | P | Bounded chunks, marker and withdrawal. External egress and queue cancellation pending | .3 |
| E12 | P | Independent image rollback. No full restoration of observations | .4 |
| E13 | P | Stale cutover invalidation. No actual replica transfer | .4 |
| E14 | P | Parent ownership, immutable DAG and missing parent. Scientific review deferred | .5/science |
| E15 | P | Catalog DEBUG and sanitized model denial. Provider telemetry deferred | .5 |
| E16 | P | Deferred rejection, lost acknowledgement and primary replay. Combined restore pending | .3 |
| E17 | D | Private inference disabled | .5/future |
| E18 | P | Empty, populated and legacy upgrades plus baseline journal suite. No importer | .5 |
| E19 | D | Multipart disabled | .5/future |
| E20 | P | Authority outage, resolution proof and approval invalidation. No external journal | .4 |
| E21 | M | Pending marker blocks next admission. Already admitted chunk may arrive | .3 |
| E22 | M | Existing cancellation and competing marker tests retained | .3 |
| E23 | P | Promotion revoked in both orderings via synthetic grants. Real session gate pending | .2 repeat |
| E24 | P | Foreign key, revoke and inventory limits. Independent maintenance credentials pending | .2 repeat |
| E25 | P | Four scoped writes with identical and distinct inputs. Timing and cache analysis pending | .2 repeat |
| E26 | P | Exact staged replacement and missing approval. Broader consent replay matrix pending | .3 |
| E27 | M | Early hold blocks claim, late hold records incident | .4 |
| E28 | P | Old primary blocks retry until witness matches. Missing-byte repair deferred | .4 |
| E29 | P | Old ticket and grant invalidation. Actual queued workers deferred | .4 |
| E30 | P | Stale delete after cutover and rollback rejected. Physical delete fencing deferred | .4 |
| E31 | P | Witnessed processing debits and separate completion allowance. Physical enforcement pending | .2 repeat |
| E32 | D | Authenticated browser history and previews | .5 |
| E33 | P | Three-level multi-parent suppression and unaffected sibling. Science integration deferred | .3 |
| E34 | M | Opaque transformation preserved, calibration erased and old image blocked | .4 |
| E35 | M | test_order_and_duplicate checks reversed retry, exact receipt and single event | .3 |
| E36 | M | Outage invalidates prior approvals, latest vector required | .4 |
| E37 | M | Recovery supersedes paused cutover | .4 |
| E38 | M | Marker invalidates both release approvals | .4 |
| E39 | M | Single stale fields and forged refreshed ticket rejected | .4 |
| E40 | P | Staged removal, changed checkpoint, failed and successful addition. Full restore pending | .3 |
| E41 | M | Joint rollback including witness denied by surviving anchor | .4 |
| E42 | P | Lost claim reply reconciled from committed state, late hold blocks disposal | .4 |
| E43 | M | Lost registry and primary replies, one symbolic generation | .3 |
| E44 | M | Two streams and acknowledgement rotation with bounded chunks | .3 |
| E45 | M | Aborted marker, competing withdrawal, fresh sign-offs | .4 |
| E46 | M | Claim replay, late hold, replica isolation across M and R | .4 |
| E47 | M | Complete attempt checkpoints, authorization and loss barriers | .2/.3 |
| E48 | M | Current exact replay, minimal historical lookup and conflicts | .3 |
| E49 | M | Typed version binding and foreign scope denial | .2 |
| E50 | M | Owner and dependency epochs, unrelated reserved and ready controls | .3 |
| E51 | M | All disposal stages, pending ancestors, competing claim and hold, obsolete map | .4 |
| E52 | M | Prior strict validators plus typed version and generation substitution checks | .3 |
