# Sprint 01.7 - Migration safety and Windows verification

The corrective branch starts at `dfb0eb257dbcf72caa272229d5266b835d8e08ae`. Its existing reconciliation commit `fab4224` already contains both `3191684` and the refreshed `feature/feed-cards` tip `6da15597fd33ff0b5f170e0023e34dbc51fe9474` (PR #35). The target has no commits missing from the candidate. No additional merge was performed.

## Default PostGIS behavior

On a new disposable `postgis/postgis:16-3.4` instance (PostgreSQL 16.4, PostGIS 3.4.3), the default search path was `"$user", public, topology, tiger`. The baseline upgraded twice but failed `alembic check`. It proposed removing 34 TIGER tables and two topology tables. Python passed 35 of 36 tests. No generated operations were executed.

The filter now checks PostgreSQL extension membership through `pg_depend` and limits its result to visible relations using `pg_table_is_visible`. It runs lazily for unqualified table reflection and caches only for that check. There is no schema override or application table allowlist. An extension table colliding with a TERRA model raises an explicit error. The initial migration is unchanged.

The live regression adds a uniquely named table and a nullable column to observations inside a caller-owned transaction on a disposable database. Alembic must report both differences. The test rolls the fixtures back, then checks again. It never runs the proposed changes. Use a dedicated test database only, since the fixture temporarily acquires a table lock.

## Verification on 2026-12-23

- Fresh database with the default search path. Initial and repeat upgrades reached `0001_foundation`. Drift checks passed before and after the suite. All 8,500 spatial reference rows remained, and all four application tables were empty after rollback.
- Python 40/40 including five live checks, zero resource warnings. JavaScript 69/69 unit tests. The screen helper is a dependency, not a separate unit test.
- Chromium ran sequentially against verified candidate assets using isolated contexts and a dedicated loopback port. The three additional field-session runs passed consecutively before the full run. The full run passed 20/22 scripts. test-browser.cjs lost its target during photo selection and test-discovery-browser.cjs timed out on reload. The server logged a MemoryError. Both scripts passed on direct reruns with a single-threaded server and unchanged assertions and timeouts. Memory pressure is a possible contributor. See the subsequent full runs below.
- The shared frontend files retain the worker refresh fix, consent workflow and field recovery behavior. The corrective change touches migration reflection, tests, CI and documentation only. No frontend or runtime service changes.

## PR #36 verification

Published head `d80b7f08d23665da4f183ebe146db98592db81e0` includes migration correction `0c3d604`. [Hosted CI run 51452299601](https://github.com/Serpentguts/TERRA/actions/runs/51452299601) passed both upgrades, Alembic drift detection, Python 40/40 with five live PostGIS tests, Node 70/70 (69 tests plus the screen helper), and Chromium 22/22 in one uninterrupted run.

The final Windows check of that head passed 40/40 Python with zero resource warnings, 70/70 Node and three consecutive field sessions. Chromium initially passed 21/22. The page reported an undefined TerraFeed while Werkzeug logged memory errors. A second complete run with reduced GPU and renderer use passed 22/22 without server memory errors. Resource pressure remains a possible contributor.

### Local corrective review

On the published head, delaying EXIF reading changed a plant photo to fungus when the active group changed. Delaying delivery of an IndexedDB waiting snapshot until after retry completion also removed the ready card. The regressions control these events directly. Ingestion now copies the session once per selection. Refreshes preserve pending queued and waiting work and discard snapshots older than an already applied refresh. Multipart validation still checks the two expected parts, JPEG filename, MIME type and markers, organ value and absence of the original file. Arbitrary JPEG bytes can contain the text PNG.

Corrected Windows worktree results were 40/40 Python including five live PostGIS tests, zero resource warnings, both upgrades and drift checks clean, Node 70/70 and three consecutive field-session passes. Chromium passed 21/22 on the first full run with a timeout on #identify-files in test-browser.cjs. The second full run put that script first and passed 22/22 without retries. Both used a dedicated loopback port, a single-threaded server and reduced Chromium resource settings where supported. Assertions and timeouts were unchanged between runs. Available virtual memory was about 414 MiB during the first run. The cause of the timeout is unconfirmed. Hosted CI must run again on the corrective changes before integration.

## Mandatory Sprint 02 prerequisites for database write APIs

Keep database write APIs unexposed until both requirements have implementation and regression coverage.

1. **Conflicting retries.** Today a duplicate owner and client ID returns the existing observation ID even when the payload differs. Derive the owner from authentication. Compare normalized create payloads atomically for the same owner and client ID. Return the same ID for identical retries and an explicit conflict for different payloads, including changes to privacy or coordinates. Preserve the original record and prevent duplicate evidence or rewards. Test concurrent submissions and owner isolation.
2. **Authorized privacy updates.** A create retry cannot serve as a privacy change. Require an explicit authenticated update with ownership or delegated authorization and stale-write protection. Moving from exact to approximate or hidden must atomically clear the exact point and prevent further disclosure through reads or exports. Require explicit authorization and validated input to restore exact location. Test denied updates, stale retries after restriction and successful transitions.

## Review limits

The filter follows the current unqualified SQLAlchemy metadata. Revisit it before enabling explicit multi-schema reflection. Alembic cannot detect every semantic change, so inspect generated SQL before use. The CI workflow now runs `alembic check` after both upgrades. Other browser engines remain unverified. Integration requires separate approval.
