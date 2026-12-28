# Sprint 02.2.2 | Database logging and transaction outcomes

Parent `953c8ca71a9f821b53a1e60313b580d6dd4d0e12`. Internal observation
services only. No migration, HTTP route, external integration or change to
the browser journal. See [02.2.1](SPRINT-02-2-1-REMEDIATION.md) for the
sanitized exception and authorization policy.

## Reproduction

On the untouched parent, six of eight external review tests passed. A standard
SQLAlchemy DEBUG capture during a synthetic create, read and receipt lookup
contained a private note and both coordinate axes. INFO contained none of
the markers. A temporary deferred unique constraint caused PostgreSQL to
reject COMMIT with 23505. The write left no receipt but was labeled uncertain.

After correction, all eight external tests passed unchanged. Their permanent
copies in test_observation_diagnostics.py use the existing disposable database
opt-in. Five additional checks cover the SQL issued for receipt lookup, logging
changes while connected, outcome classification, unprotected engine rejection
and a real lock timeout with DEBUG capture.

## HIGH-01

The shared engine uses the dedicated terra_private SQLAlchemy engine logger.
Its filter rejects DEBUG records at the emitting logger before handlers receive
result rows, including when an ancestor enables DEBUG. Parameter hiding remains
enabled independently for statement records. Other applications' loggers and
the root logging configuration are unchanged. Store requires the configured
engine at construction. Use build_engine() for synthetic observation services.

Receipt lookup resolves only action, target ID, revision and commit timestamp,
plus the current authorized head. It does not select notes, geometry, organism
facts or the consent event. Replay additionally checks the consent event.
Only matching, current, non-withdrawn replay requests need the fact projection.
Withdrawal replay returns the tombstone receipt after verification. Authorized
reads still fetch facts in a separate statement after the head lock. Existing
session and grant checks precede disclosure, including protected conflicts.

## MEDIUM-02

The database outcome and permission to retry are separate decisions.

| Evidence | Uncertain | Retryable |
|---|---|---|
| PostgreSQL integrity rejection such as 23505 at commit | No | No |
| Serialization failure, deadlock, lock unavailable | No | Yes, subject to policy |
| Lost acknowledgment, 08007, 40003 or unidentified commit failure | Yes | No |
| Ordinary failure before attempting commit without a transient abort code | No | No |

The positive rejection set covers SQLSTATE classes 22 and 23 and selected
explicit abort codes. Unknown commit failures stay conservative. Only 40001,
40P01 and 55P03 grant retry eligibility. The service never retries on its own.
Use the same operation key, current authorization and bounded retries. On
uncertainty, query the primary for the original receipt. A missing receipt
does not prove rollback. Never automatically resubmit exact location.
The withdrawal acknowledgment test confirmed one terminal revision, cleared
geometry, denied subsequent reads and an identical receipt on reconciliation.

## Limits

The filter protects the configured application engine. It cannot govern
external telemetry, PostgreSQL logs, custom SQL listeners, debuggers capturing
locals or later removal of logging safeguards by privileged code. Do not
interpolate private values into literal SQL. Recheck logging behavior when
upgrading SQLAlchemy or changing engine configuration. The tests use synthetic
records only. Independent restriction history and restoration after loss of
the primary remain production requirements. No hosted CI was run.

## Local verification

- Python discovery 159/159 including all 146 prior cases, 13 new tests and
  5 live PostGIS cases in the total. No skips or ResourceWarnings.
- Node 94/94 with serial execution.
- Disposable PostgreSQL 16 / PostGIS 3.4, default search path. Empty and
  populated upgrades twice to 0005_observation_commands. No drift on either
  path or after discovery. All synthetic rows in ten prior application tables
  and 8,500 spatial reference rows remained intact.
- Chromium passed 23/23 scripts sequentially without retries, including
  28/28 integrity cases. The runner used a loopback Flask server with its
  ephemeral port substituted in memory.

Ready for independent corrective review only.
