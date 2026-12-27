# Sprint 02.1.3 | Credential identity and last-method protection

Base c6ed15f42a55b80494d3449f34e9e9b4a8d87340. Local corrective review only.

## HIGH-01 reproduction and correction

Before editing, the original independent mixed-record test failed against a
disposable PostGIS database. The same issuer and subject arrived as an Identity
and a subclass. Dataclass equality considered the records different. Retirement
left zero active methods, revoked the initiating session and logged success.

In terra_foundation/identity.py, _change resolves the current binding under the
exclusive principal guard. For retirement it reads the already linked alternate.
For link or direct replacement it uses the row returned by the unique insert.
Both persisted keys consist of issuer and subject. The alternate must be active,
belong to the same principal and differ from the current key. Retirement updates
only the resolved current row. The guard serializes reciprocal operations.

Denial rolls back the transaction before the existing sanitized binding_change
denied event is written. The permanent regression compares all actor binding
and session fields, checks exactly one new denial and no added retirement
success, and proves the original session still authorizes. The original review
script only queries actor-specific retirement events, so it now reports none.

Adjacent login, enrollment and collision handling use issuer and subject and
the permanent principal UUID. No other adapter object comparison was found.
No database migration, frontend or authentication route change was needed.

## Windows verification

- Python 104/104 including live PostGIS 5/5. Zero skips and ResourceWarnings.
- JavaScript 94/94. All eight independent cases are permanent in
  test_credential_identity.py and test-context-guard.cjs. The original external
  scripts also passed unchanged, Python 4/4 and JavaScript 4/4.
- Reciprocal retirement passed seven times including discovery, the unchanged
  review suite and five extra repetitions. Each run retained one active method.
  Rollback and concurrent fresh authentication also passed.
- Additional cases cover same subject with distinct issuers, same issuer with
  distinct subjects and forbidden adapter equality, retired alternates, missing
  bindings, foreign ownership and suspended foreign principals. A binding's
  inactive state is represented by revoked. Suspension is principal-level.
- Disposable PostgreSQL 16 / PostGIS 3.4 upgraded through 0003_bindings,
  then twice to 0004_session_discard after synthetic seeding. Principal,
  bindings, session values, observation and ownership matched. The new field
  was null. The spatial reference count stayed at 8,500. Alembic check reported
  no drift before discovery, after discovery and after independent tests.
- Chromium 23/23 scripts in one sequential run without retries, including
  28/28 integrity cases. A loopback Flask server used an ephemeral port
  substituted in memory. These scripts exercise the account-free frontend.

## Limits

All verification was local and synthetic. Guarded service operations assume
all binding writers follow the principal locking protocol. Direct database
writes are outside this guarantee. Authentication adapters must still verify
both credentials, freshness and intent. Real provider assurance, recovery
and protection against arbitrary DOM writers remain outside scope.
