# Sprint 02.2 | Internal observation storage

Review base `v0.2.0-identity.1` at `4ecdf0c2c3abe023f1484d273606b787281b4a1d`.
See the [architecture](SPRINT-02-0-ARCHITECTURE.md), [contracts](SPRINT-02-0-CONTRACTS.md)
and [amended threat model](SPRINT-02-0-THREAT-MODEL.md).

## Scope and trust

Only synthetic tests compose [Store](../terra_foundation/observation_store.py).
No route, authentication provider, browser queue, automatic import, external
storage, publication or startup migration is added. The existing browser journal
stays local and account-free. The service assumes a trusted origin from server
configuration and a previously authenticated RequestContext. Synthetic setup
explicitly grants the owner role on resource ID equal to workspace ID. An
unrelated owner grant in the workspace is insufficient. Observation access
also requires the permanent principal in observation_owners and the matching
workspace in observation_heads. A client cannot select the owner.

An observation is a permanent server UUID. Only new account records have a
head. The legacy non-null owner_ref contains an opaque per-record compatibility
value. It is never read as authority. Existing rows, including adjudicated
owners without account heads, stay outside this service. The former trusted
create helper retains its old local-reference semantics for legacy records.
Never use it for authenticated commands. Legacy review and reward paths now
reject account records because they lack source-revision checks.

## Internal commands

| Command | Input | Successful database effect |
|---|---|---|
| create | Operation UUID doubles as client ID, absent target, O=0, complete facts and privacy | Facts, owner, workspace head at O=1 and receipt |
| edit | Target UUID, current O, complete facts | Replace date, group, name and notes only |
| privacy | Target UUID, current O, complete desired privacy and optional point | Clear geometry for hidden or approximate, require fresh exact approval to store any point |
| withdraw | Target UUID and current O | Terminal head, no geometry, no original date, name, group or notes, no further edits |

Each accepted mutation creates one revision and advances O once. The internal
precondition is a positive integer paired with its target. HTTP ETags and JSON
parsing are outside this increment. A new operation with an obsolete O raises
Stale. Reusing a committed key with changed intent raises Conflict. Invalid
typed input raises ValueError. Missing and inaccessible private records raise
Denied. Do not return raw exceptions to clients.

The terminal record retains UUIDs, owner and operation lineage. The existing
non-null fact columns require inert placeholders (1970-01-01, other, withdrawn
and empty text). They are never returned as a live observation. Any future
aggregate query must explicitly exclude tombstones. This is logical withdrawal,
not erasure of backups or WAL.

### Lock order and reconciliation

At PostgreSQL READ COMMITTED, take shared principal authority, lock the session
and relevant grants, then reserve (principal, workspace, operation) using the
operation primary key. Another transaction submitting the same key waits for
commit or rollback. For an existing record lock the authorized head before
reading facts in a new statement. This prevents a read waiting on a privacy
change from combining a new revision with older joined geometry. Recheck
authorization and clock deadlines after lock waits before renewing idle time.
Revocation takes the exclusive principal lock. The initial check defers renewal
only for Store. The original authorization service keeps its default behavior.

The observation write, owner mapping, revision, receipt, consent-event uniqueness
and successful audit commit together. A rejected command rolls back its reservation.
Denied and conflict audit events are recorded separately without submitted data.
Unexpected failures propagate and roll back. Reconciliation uses lookup on the
primary. A missing receipt while the first transaction is open is inconclusive.
Retain the key and do not invent a replacement key on timeout.

A minimal receipt contains operation, action and the resulting revision reference.
Replays compare the typed normalized command against the unchanged current
projection, including target, expected revision and consent event. An identical
withdrawal can return its tombstone receipt. Older creates cannot restore a
withdrawn or edited record. Within 90 days lookup can report the original result
reference even after revision advancement. After that it returns no result
reference and retry conflicts. The key remains reserved. Physical compaction,
retention approval and independent backup recovery remain open. There is no
stored response body or historical point in the revision log.

### Exact location and privacy

Point values are signed integer units of 0.00001 degree in WGS84 longitude,
latitude order. Decimal conversion rejects excess fractional digits and
nonfinite values. Exact geometry is disabled without a trusted synthetic
approval resolver. Tests use private process memory. The resolver must be
side-effect-free, local and bounded. No network call occurs under a lock.

The fixture represents prior affirmative reauthentication. Its public event UUID
is a correlation ID, never sufficient authority. Match principal, workspace,
session generation, operation, variant, target, revision, all normalized input,
purpose, destination and a maximum five-minute validity interval. Check again
after recording the unique event in the database transaction. Rollback does
not spend approval. A proven committed duplicate needs no second consumption.
No real issuance API, credential, consent handle or persistent staging payload
exists. Real issuance requires its own reviewed owner check, non-restorable
staging, expiry cleanup and invalidation protocol. The fixed group vocabulary
and UTC observation-day cutoff are provisional synthetic conventions.

### Scientific boundary

(observation_id, revision) is the stable composite key in observation_revisions.
[Scientific input interfaces](../terra_foundation/science_inputs.py) describe
versioned evidence generations, sampling events, protocols, measurements, unit
definitions, uncertainty models and overlapping spatial units. Aggregate scopes
need explicit input revisions and independent decisions. No evidence adapter
is installed. Store.is_current checks only the current authorized snapshot.
Future workers must reauthorize, lock sources in stable order and recheck
the current revisions at the actual point of use. No observation command
writes a decision, asserts verification or issues XP.

## Threat coverage and limits

| Threat | Exercised controls |
|---|---|
| T02, T15 | Owner and workspace isolation, CSRF, unrelated grants, logout and grant revocation in both lock orders, expiry after authorization |
| T04, T19 | Concurrent identical and conflicting creates, stale edits, lost responses, uncommitted lookup, changed intent, expired receipt, competing withdrawal and retry |
| T14 | Point substitution, axis swap, precision, terms, wrong session, expiry, wrong target or revision, replay, event collision and rollback |
| T12, T16 | Additive migration, unchanged legacy data, terminal head and restriction in the current database. Independent disaster recovery remains unverified |
| T21 | Owner revision checks and isolation from legacy science and rewards. No reviewer, assignment or scientific decision API |

**Production gate remains closed.** The transaction protects a live primary.
Restoring an older database can lose its tombstones and receipts. Before real
use require the independently durable restriction marker, deny fence, journal,
high-water check, fail-closed recovery and operator release described in the
architecture. No claim of A16 recovery across primary loss is made here.
Keep writes and delivery disabled on restored copies pending reconciliation.
Also require database role isolation, parameter and error redaction, service
quotas, review of exact-location staging and approval of retention. No hosted
CI or deployment was requested.

## Local verification

Windows PowerShell, isolated worktree, synthetic fixtures and disposable
PostgreSQL 16 / PostGIS 3.4 with default search path. No existing DB URL was
used. Tests commit synthetic rows, so only run with a disposable database.

| Check | Observed |
|---|---|
| Python unittest discovery with live tests enabled | 132/132, no skips or ResourceWarnings |
| Existing regression floor | 104/104 including 5/5 LivePostGIS |
| New observation tests | 28/28 in test_observation_store.py |
| Node serial test runner | 94/94, zero skipped |
| Chromium | 23/23 scripts sequentially without retries, including 28/28 nested integrity cases |
| Empty database | Upgrade to 0005 twice, Alembic check clean |
| Populated database | Upgrade through 0004, seed, upgrade twice, checks clean before and after discovery |

Python used UTF-8 mode, TERRA_RUN_DB_TESTS=1 and unittest discovery with
ResourceWarning reporting enabled. Node used --test-concurrency=1 on non-browser
test-*.cjs files. Chromium ran on loopback with an ephemeral port substituted
in memory. The final browser run completed without script failures.

For the populated check, compare complete ordered rows before and after each
upgrade. The fixture held one principal, one session, two bindings (active and
retired), one grant, one audit event, one ownership link, two observations
(including an unmatched exact point), one evidence row, one review and one
reward. All surviving field values matched, including 8,500 spatial reference
rows. All three new tables started empty. Original rows were also checked after
test discovery. No legacy owner inference, destructive downgrade or migration
of browser data occurred.

The rollback test raises after writing the success audit and verifies that no
owner, operation, revision or success audit persists. The same synthetic
approval can then complete the original request. Contention tests observe
actual PostgreSQL blocking before releasing the leading transaction.
Deployment rollback remains disabled. Keep services offline on upgrade
failure and use forward repair or an isolated reviewed restore.

**Review disposition:** ready for independent corrective review of internal
foundations only. Do not authorize real account writes on these results.
