# Sprint 01.7 - Migration safety and Windows verification

The corrective branch starts at `dfb0eb257dbcf72caa272229d5266b835d8e08ae`. Its existing reconciliation commit `fab4224` already contains both `3191684` and the refreshed `feature/feed-cards` tip `6da15597fd33ff0b5f170e0023e34dbc51fe9474` (PR #35). The target has no commits missing from the candidate. No additional merge was performed.

## Default PostGIS behavior

On a new disposable `postgis/postgis:16-3.4` instance (PostgreSQL 16.4, PostGIS 3.4.3), the default search path was `"$user", public, topology, tiger`. The baseline upgraded twice but failed `alembic check`. It proposed removing 34 TIGER tables and two topology tables. Python passed 35 of 36 tests. No generated operations were executed.

The filter now checks PostgreSQL extension membership through `pg_depend` and limits its result to visible relations using `pg_table_is_visible`. It runs lazily for unqualified table reflection and caches only for that check. There is no schema override or application table allowlist. An extension table colliding with a TERRA model raises an explicit error. The initial migration is unchanged.

The live regression adds a uniquely named table and a nullable column to observations inside a caller-owned transaction on a disposable database. Alembic must report both differences. The test rolls the fixtures back, then checks again. It never runs the proposed changes. Use a dedicated test database only, since the fixture temporarily acquires a table lock.

## Verification on 2026-12-23

- Fresh database with the default search path. Initial and repeat upgrades reached `0001_foundation`. Drift checks passed before and after the suite. All 8,500 spatial reference rows remained, and all four application tables were empty after rollback.
- Python 40/40 including five live checks, zero resource warnings. JavaScript 69/69 unit tests. The screen helper is a dependency, not a separate unit test.
- Chromium ran sequentially against verified candidate assets using isolated contexts and a dedicated loopback port. The three additional field-session runs passed consecutively before the full run. The full run passed 20/22 scripts. test-browser.cjs lost its target during photo selection and test-discovery-browser.cjs timed out on reload. The server logged a MemoryError. Both scripts passed on direct reruns with a single-threaded server and unchanged assertions and timeouts. Memory pressure is a possible contributor. A clean full run remains unconfirmed.
- The shared frontend files retain the worker refresh fix, consent workflow and field recovery behavior. The corrective change touches migration reflection, tests, CI and documentation only. No frontend or runtime service changes.

## Review limits

The filter follows the current unqualified SQLAlchemy metadata. Revisit it before enabling explicit multi-schema reflection. Alembic cannot detect every semantic change, so inspect generated SQL before use. The CI workflow now runs `alembic check` after both upgrades. Hosted CI and other browser engines have not been verified. Integration requires separate approval.
