# Sprint 02.1.2 independent review handoff

Base 53d4fd4f882f5acd456fd95c91570f176e9ebe18. Internal synthetic fixtures only.
No Flask route, browser registration, real recovery flow or provider was added.

## Before and after

On the original revision the independent Python suite passed 9/11. A verified
alternate already linked to the same principal collided with the proposed insert.
Fresh login attempted to revoke the already revoked initiating handle a second time.
The independent JavaScript suite passed 5/7. An ordinary presenter returning a
promise and one detaching work both painted A after B.

All 11 Python and seven JavaScript cases now run in test_identity_lifecycle.py
and test-context-lifecycle.cjs. The staged case specifies retirement intent.
Presenter cases check rejection before dispatch as well as the final view after
delayed work. The other account tests use the new model instead of callback writes.

## Account boundary

Only the trusted coordinator owns accountContext(), activation and snapshot reads.
Capture the request function with state.capture() before scheduling any work.
Pass only that lease to detached work. Call request(send, {prepare}) with
data-only functions. The newest request in the active generation may commit
plain text. Read the frozen snapshot synchronously at render time and use a
text sink. Never enqueue old snapshots or render exception details directly.
Current failures propagate to the coordinator. Delayed error handling must use
the original lease. Each activation creates a distinct scope even on return
to the same actor. Lock clears the model before aborting prior work.

This is an internal model, not a JavaScript sandbox. Code with arbitrary DOM
access, cached private data or the ability to acquire a new lease can bypass
the contract. Future integration must restrict controller access, clear actual
UI and caches at boundaries and revalidate restored pages. The existing local
frontend has no account integration.

## Credential boundary

A trusted adapter must verify both distinct credentials, one-time intent,
session context, workspace and freshness. Link and replacement require a new
binding. Explicit retirement requires a different active binding already owned
by this principal. The principal lock serializes changes and protects the last
method. Retirement, invalidation and success audit commit together. Neither
ownership nor grants move. Retired identifiers stay reserved.

Upgrade to 0004_session_discard before using these services. The nullable
timestamp on the initiating revoked row permits one discard with fresh independent
authentication of an active binding for the same principal and workspace. It
expires at the earliest of five minutes, idle expiry and absolute expiry. No
session is revived. A subsequent bulk invalidation clears pending discards.
An expired marker requires a clean login without a previous handle. Provider
exceptions and explicit denials are audited separately without provider payloads.

Synthetic adapters cannot establish real provider assurance. Production use
requires separately reviewed single-use verification, provider outage handling,
and independent recovery adjudication with notification, revocation and audit.
Do not infer identity from a matching email or transfer ecological ownership
during recovery. Failure to prove both methods must leave credentials unchanged.

## Windows verification

- Python unittest discovery with live DB enabled passed 96/96 including 5/5
  LivePostGIS and 15/15 lifecycle tests. Zero skips or ResourceWarnings.
- Node serial test run passed 90/90 including nine lifecycle cases.
- Chromium passed 23/23 scripts in one pass including 28/28 integrity cases.
  The runner used a loopback Flask server on an ephemeral port, substituting
  that port in memory. These scripts cover the existing account-free frontend.
- Disposable PostgreSQL 16 / PostGIS 3.4 upgraded through 0003, then to head
  twice with seeded synthetic principal, active and retired bindings, session,
  observation and ownership. Prior values matched, discard marker was null,
  and spatial_ref_sys retained 8,500 rows. Alembic check found no drift before
  or after discovery. No destructive downgrade was attempted.

Local verification only. Stop for independent review.
