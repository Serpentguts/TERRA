# Sprint 02.1 | Internal identity foundation

**Independent review candidate. Not an account release.** Based on v0.1.0 through planning commit 058bf260a00ec231c3c0bacbb0db3269bb984243. See the [review amendments](SPRINT-02-0-ARCHITECTURE.md), [threat register](SPRINT-02-0-THREAT-MODEL.md) and separate [OIDC comparison](SPRINT-02-1-OIDC-OPTIONS.md).

## What runs

- Flask, its asset allowlist, existing JavaScript UI, journal, photos and external services are unchanged. No login, callback, session, grant or private database endpoint is registered. Nothing auto-imports local data. Account-free operation still requires no database.
- Only test_identity.py contains a synthetic adapter. It requires an explicit test-only configuration and rejects the application configuration. There is no environment switch, default provider, seed role or production fixture factory. The internal login function accepts a trusted adapter instance. Never construct one from request data. Tests model validated outcomes only. They do not parse tokens, authenticate actual people or certify a provider.
- The identity module imports no identity SDK. A future integration must map its validated issuer and subject to Identity, preserving both exactly. The immutable principal UUID remains internal. Repeated logins resolve the same binding. Email, profile name, project membership and local browser IDs grant nothing.
- The authorization wrapper accepts a trusted action, canonical HTTPS origin, server-selected resource resolver and domain operation. No callback or authority data can come from an HTTP body. Keep existing observation services internal. They are not retroactively protected by this module. Future adapters must route every private command through a scoped guard. Do not expose unrestricted database connections to untrusted callers.

## State and transactions

0002_identity adds identity_principals, identity_sessions, identity_grants and identity_audit, plus an update trigger protecting principal ID and issuer/subject binding. The versioned table definition in identity_v1.py is shared with migration 0002. Freeze it on integration. Do not edit older table definitions as new migrations are added. No seed data or observation backfill. The schema creates no automatic rights for existing owner_ref values. Use distinct migration and runtime roles before a pilot, prohibit principal deletion or reassignment and restrict audit modification. No destructive downgrade.

Only server-generated random session and CSRF handles leave the internal issuance boundary. Python standard-library secrets and hashlib provide randomness, comparison and storage digests. No passwords or provider tokens are stored. A session binds actor, workspace and a fresh context UUID. The server enforces idle and absolute limits (30 minutes and 12 hours) using PostgreSQL wall time. Rotation revokes the prior session in the same transaction. No caller-selected handle is adopted. The login caller must pass the actual previous server session on a switch. There is no HTTP cookie integration yet.

Each protected call locks the stable principal row FOR SHARE before the session row and scoped grant rows, then calls the trusted resource resolver. The resolver must lock and re-read authoritative state in the same transaction. Expiry is checked again after those waits. The operation should execute the protected statement immediately on that connection, without further authority waits, nested commits, streaming or external side effects. Success and its audit event commit together. Denial rolls back first and records only a fixed action and outcome without untrusted data. Success and revocation events also carry a pseudonymous actor ID. Audit access, retention and redaction in infrastructure need separate approval.

Trusted session revocation, suspension and grant removal take the principal guard exclusively. A guard holder finishes before revocation can commit. When revocation wins, waiting use rechecks and fails. Grant removal conservatively ends all of that principal's sessions. Switch locks principals by UUID order. Every future authority writer must obey the guard order, rotate sessions on privilege change and lock any additional shared scopes. Direct arbitrary SQL is outside this service guarantee. No public role mutation path exists. Current grant lookup locks active grants in the workspace. Profile and narrow this before high-volume use.

| Action | Required scope and relationship |
|---|---|
| Read or edit own | Matching actor, workspace, resource, live owner grant and current owner |
| Review | Matching reviewer grant, named assignment, current qualification, consent and independence. No owner or contributor and no overlapping coordinator or certifier role |
| Assign or certify | Matching authorized role and independent actor, no self-selection, dual authority or reviewer role on the same resource |
| Unknown or missing | Denied |

Role names cannot be supplied in place of service actions. Authorization permits a check only. No scientific decision, real qualification registry, grant creation, evidence delivery, reward or settlement is implemented. The resolver must eventually derive current assignments, conflicts and qualifications from locked domain rows. Storage, inference, communication and any future settlement remain outside the identity adapter.

## Shared-device boundary

account-context.mjs is an unserved, in-memory state model tested under Node. It clears projections, cancels requests and rejects late response delivery across context changes. The host must wire pagehide, restored pages, focus revalidation, tab notifications and a synchronous view-clearing callback in a separately reviewed account-only origin. An offline logout stays locked until acknowledged within this running model. Pending state cannot survive process loss. Do not rely on JavaScript for server revocation. Browser profiles shared by people still share local-only data. No browser storage or existing local token is inspected by this model.

## Threat coverage and outstanding controls

| Register | Evidence in this increment | Still required |
|---|---|---|
| T01, T02, T15 | Immutable identity, fixation, invalid contexts, scope denial, session expiry, suspension and two real PostgreSQL lock orderings each for session and grant revocation | Provider logout propagation, administrative controls and delivery authorization |
| T03, T17 | Exact origin and CSRF context checks plus simulated account switch, restored page, late responses and offline logout | Browser cookie policy, CSP, CSRF integration on all routes, restart recovery and real multi-tab testing |
| T08, T20 | Reviewer eligibility, role separation, self-appointment denial and consent checks on synthetic projections | Independent credential authority, active consent registry and assignment revocation tests against real domain tables |
| T10, T11, T22 | Negative Flask exposure checks, minimized audit fields, synthetic claim rejection and unchanged dependencies | Existing proxy hardening, operational redaction, dependency review, real OIDC conformance and outage tests |

No production claim for the remaining threat register. Retain loopback operation and publication disabled. Only use TERRA_RUN_DB_TESTS=1 on a migrated disposable database. The concurrency tests intentionally commit synthetic sessions, grants and audit rows visible to other connections. Never point them at a persistent or user database.

## Windows verification

- Python unittest discovery with ResourceWarning reporting passed 60/60, zero warnings. This includes 42 baseline cases (five live PostGIS) and 18 additional tests (17 database-backed and one exposure check).
- PostgreSQL 16.4 and PostGIS 3.4.3 on disposable tmpfs with default search path. Upgrade 0001_foundation, seed one synthetic hidden observation, upgrade head twice, check drift before and after tests. Head 0002_identity. Owner, notes, hidden privacy and absent geometry preserved. All 8,500 spatial reference rows remained. No persistent user database touched.
- Node sequential non-browser suite passed 75/75, including the original 72 and three account-context tests.
- Chromium on isolated loopback port, publication disabled. First run 22/23 with a 30-second timeout on #identify-files in test-browser.cjs. A later Windows sample showed about 951 MiB free. Fresh full sequential run 23/23 with no retries, 2,227 MiB free before that script. Integrity 28/28 on both runs. No test assertion or timeout changes. Memory pressure is plausible but unconfirmed.
- No hosted CI or real identity integration. Independent review should examine the trusted resolver boundary, privilege-change ordering, fixture exclusion, session expiry after waits, audit retention and the intermittent browser timeout before publication.
