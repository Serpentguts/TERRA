# Sprint 02.1.1 | Independent review candidate

Parent 1397adb1f02c581138f747adf8072bbe20942d93. Internal synthetic work only. This increment supersedes the binding and switching details of [02.1](SPRINT-02-1-IDENTITY.md). No provider, runtime configuration, dependency, Flask route, production cookie or local storage change.

## Corrective evidence

Before editing, the external Node review passed 2 of 4 and the Python review passed 7 of 10 on the parent. The two stale UI cases failed. A missing grant terminated a valid session, an unknown session emitted a false revocation event, and a suspended prior principal blocked a separately authenticated account. All 14 expectations are now permanent in test-context-review.cjs and test_identity_review.py. The async presentation case has been adapted to the new contract. Its no-stale-output assertion is retained. The obsolete free-running async presenter signature is rejected in a separate test.

| Threat | Control and coverage |
|---|---|
| T01, T17 | Switching or locking invalidates old generations. Late validation, preparation, transport and logout outcomes are fenced. Fresh independent login can discard a suspended prior context. A suspended destination remains denied. |
| T02, T03, T15 | Login rechecks the live binding after locking. Linking requires the current context, workspace, session, origin and CSRF. No-op revocation reports unchanged. Only an actual grant transition rotates that user's sessions. |
| T01, T20, T22 | Separate unique binding and permanent principal. Duplicate issuers with different subjects and separate issuers are distinct identities. Collisions, wrong current proof, invalid second proof, replay, expiration, changed intent, stale sessions and competing linkers fail closed. Reviewer and grant guards remain in force. |
| T12 | 0003_bindings adds identity_bindings and observation_owners with foreign keys. Existing principal IDs and ecological rows stay intact. Ownership is never inferred from unverified strings. |

## Integration contracts

**UI.** request(send, present, prepare) keeps network and asynchronous preparation free of UI side effects. Use prepare for decoding, formatting and any suspended work. The final presenter must apply a synchronous update only. Declared async presenters are rejected before dispatch. An ordinary callback can still schedule its own detached work. JavaScript cannot revoke arbitrary side effects. Do not enqueue writes from presenters or render an error after another asynchronous wait without a new scope check. The module is internal and unserved. Page lifecycle and real multi-tab HTTP behavior still require review.

**Identity.** The original issuer and subject columns on identity_principals remain immutable first-enrollment history for additive compatibility. Only identity_bindings resolves login authority. Each issuer/subject pair has one permanent principal. A revoked row is a tombstone and cannot be reused. A provider change never edits an ecological record or creates a second principal for the successful replacement. Owner resolution requires a separately adjudicated observation_owners row. Legacy owner_ref is preserved and never used as login proof. There is no bulk ownership assignment or new CRUD API.

**Trusted change ceremony.** A server-selected adapter consumes fresh proof of both the current credential and the intended new credential plus an explicit link or replace decision bound to the live context and workspace. The test ceremony uses single-use synthetic outcomes. The result is a trusted internal value, never a DTO accepted from a client. The original active binding must belong to the authenticated principal, and the proposed binding must be unused. No email, display name or submitted actor ID participates. A concurrent first login that already assigned a different principal blocks linking. Never merge accounts to resolve a collision.

Call change_binding only from a trusted composition root. Inside the principal lock the service checks current session authority, claims the unique binding, rechecks time after contention and rejects proofs at least five minutes old or from the future. A replacement retires the old binding only after the new claim succeeds. Session invalidation and audit are in the same transaction. Fresh login is required. Linking retains both credentials. Prior provider loss, credential recovery, verified human adjudication, provider callbacks and real consent UI remain out of scope. Plan linking before disabling the old provider. No mock route exists.

**Operational limits.** Existing grant administration remains privileged internal code. Runtime database permissions, retention and recovery procedures need review. Raw external identifiers in the historical columns and binding table are sensitive. Do not run an older identity service after switching to the new authoritative binding map. Quiesce identity writes during migration and verify the mapping before reopening. Never roll back by re-enabling a retired credential. The migration deliberately refuses destructive downgrade. Future adoption must review malformed legacy identifiers and reconcile any missing links without guessing.

## Local verification

- Python 81/81, no skips or ResourceWarnings. Includes the 60 prior tests, 10 independent Python cases and 11 additional binding/revocation cases. All five baseline live PostGIS cases passed. Concurrent login versus replacement used the actual PostgreSQL worker wait edge.
- Node 81/81, including 75 prior cases, four independent cases and two additional presenter/error cases.
- Chromium 23/23 sequential scripts with no retries in the completed run. Integrity 28/28. Isolated loopback port and publication disabled. The earlier monitoring call was interrupted. The completed run covers the unchanged local frontend, not an account UI.
- Disposable PostgreSQL 16.4 with PostGIS 3.4.3 and default search path. Upgraded through 0002_identity, populated synthetic active and suspended principals, a revoked session and grant, and one hidden legacy record. Two upgrades to head ended on 0003_bindings. Both principal mappings matched, session, grant and record snapshots were unchanged, zero ecological owners were inferred, and 8,500 spatial reference rows remained. Alembic drift checks before and after tests were clean.
- The source branch is local only. No hosted checks or real provider verification. Do not run database tests against persistent user databases. They intentionally commit synthetic data.
