# Sprint 02.2.1 | Observation diagnostic and authorization corrections

Parent 529adac6b00cd9d1dd1f7f59784457d9fbdfb6d4.
Internal synthetic verification only. No new API, provider, schema change or
data migration. The [02.2 storage design](SPRINT-02-2-OBSERVATION-STORAGE.md)
still governs ownership, receipts, privacy and withdrawal.

## Reproduction and acceptance

Before editing, the original external independent suite on disposable PostGIS
passed 7/9. A forced insert lock timeout included the private note and both
axes in the SQLAlchemy error text. A withdrawal waiting on a newer head
returned Stale after the synthetic clock exceeded session idle expiry.

All nine cases are now in test_observation_safety.py under the existing live
database opt-in. The timeout case expects the service exception in place of
a raw driver wrapper. It still requires SQLSTATE 55P03, no private markers and
no committed receipt. It also examines the formatted traceback, repr and
exception attributes and rejects raw driver fields and chained exceptions.
The expiry case requires Denied without a chained stale error. Five additional
cases cover edit timeout and same-key recovery, lost commit acknowledgment,
denial-audit failure, classification and expired grants.

## HIGH-01 | A14 and T19

The shared engine hides bound SQL parameters. Store translates SQLAlchemy
and psycopg errors after the transaction context exits, including failures
of the separate denial audit. It raises StorageFailure outside the original
exception handler. No driver exception, statement, bound values or driver
message is attached to the service error.

Only 55P03 (lock unavailable), 40001 (serialization failure) and 40P01
(deadlock) indicate retryable aborts. There is no automatic retry. Use bounded
backoff and the same operation ID, verify current permission and consent, and
never silently resubmit exact data. Unrecognized failures are nonretryable.
An ambiguous commit acknowledgment on a write is flagged uncertain. Look up
the original operation on the primary. Missing results do not prove rollback.
The acknowledgment test commits in the disposable database and then raises
a driver error. It reconciles the original receipt and checks for one revision.

## MEDIUM-01 | A15

A conflict from the operation is held as its type only. Under the original
transaction locks, revalidate the session, workspace grant and clock before
disclosing any conflict. Skip idle renewal on the conflict path. Expired
requests get Denied and a denial audit, while authorized callers retain the
original conflict category. Successful operations still require final
authorization and audit before commit. The existing rollback and independent
denial-audit boundaries remain in place.

## Remaining limits

Application redaction does not control PostgreSQL server diagnostics, external
telemetry or debuggers capturing locals. Require server and monitoring policies
before any real data, and use the configured engine. Unexpected programming
errors are not converted into retryable database failures. If audit storage
itself is offline, no durable denial event can be guaranteed. Restore history,
real consent staging and independent privacy restriction journaling remain
separate production gates. No hosted CI was run.

## Windows verification

- Python unittest discovery with DB tests enabled passed 146/146, zero skips
  or ResourceWarnings. Includes the prior 132, all 5 LivePostGIS cases and
  14 observation safety cases (nine incorporated and five new).
- Node serial runner passed 94/94. Chromium passed 23/23 scripts in one
  sequential run without retries, including 28/28 integrity cases. Flask
  ran on loopback with an ephemeral port substituted in memory.
- Disposable PostgreSQL 16 / PostGIS 3.4 with default search path. Empty
  database upgraded to 0005_observation_commands twice. Separate database
  populated at 0004 and upgraded twice. All seeded rows in ten application
  tables and 8,500 spatial reference rows were preserved. Alembic check
  reported no drift for either path or following discovery.

Ready for independent corrective review only.
