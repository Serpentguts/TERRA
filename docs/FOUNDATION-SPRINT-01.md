# TERRA Foundation Sprint 01

## Review base and audit

- Base: PR #33, `feature/feed-cards`, commit `148978212e4d243f328a77fa36b571a5de3a4d57`.
- Main at audit: `35c822abfe48cc5658943a50da2fb6335a2ec9aa`. PR #33 is 22 commits ahead and zero behind. Do not merge or retarget this sprint into main until #33 has been reviewed.
- Compared all fetched remote branches using `git log --right-only --cherry-pick --no-merges HEAD...BRANCH`. Older observation, local workflows, navigation, avatar, terrarium, quests, exports, agent, XP, dashboard, dex, habitats/weather, visits, microorganism, field sessions, note prompts, safe deletion, and JSON restore branches have no unmatched non-merge patches. Historical merge commits can differ.
- Exception: `fix/species-autocomplete-filtering` has two unmatched commits (`75033de`, `8d992e8`). Audit separately; not cherry-picked here. This does not prove the fix is needed or absent from current behavior.
- Proposed stacked PR: `foundation/sprint-01` into `feature/feed-cards` so only foundation work is reviewed. Retarget only after the base is merged or the stack is reconciled.

## Architecture and boundaries

Flask and the existing static UI remain in place. Browser localStorage and IndexedDB continue to own the local journal, photos, projects, legacy XP and demo feed. No browser data is uploaded, migrated, reset or modified by this sprint.

The opt-in PostgreSQL schema stores observation ownership references, stable client IDs, WGS84 point geometry (SRID 4326), evidence references, independent scientific review decisions, and an idempotent digital XP ledger. Scientific evidence triage distinguishes missing evidence from ready-for-review. It never assigns a verified identification. A trusted reviewer must make a separate decision with a rationale. Rewards consume that decision, never change it, and issue a development-only 10 XP per verified observation per policy version. No collectibles, financial value, crypto, or integration with the existing local XP counters is added.

Owner and reviewer references are provisional identifiers rather than an authentication system. The service layer assumes trusted, authorized callers and verified evidence references. No new public write or read API, synchronization, account linkage, public location sharing, or photo storage is exposed. Hidden and approximate records never store an exact point; approximate geometry is withheld pending a region model. Schematic local map coordinates are not WGS84 coordinates and must never be silently converted. Legacy six-field records, richer optional metadata, backup formats and photos remain untouched; a future explicit import/sync will require a versioned mapping and consent. A review change does not yet revoke previously issued XP; adjustment/reversal accounting is deferred. Existing frontend rewards remain local/demo only.

## Local development

1. To retain the existing local-only mode, install `requirements.txt` and run `python server.py` as before.
2. For database development, install `requirements-foundation.txt`.
3. Set a strong dev-only `TERRA_DB_PASSWORD` and run `docker compose up -d db`. The database port binds to loopback; named volume `terra_pgdata` retains data. Do not remove the volume.
4. Export `TERRA_DATABASE_URL=postgresql+psycopg://terra:YOUR_URL_ENCODED_PASSWORD@127.0.0.1:5432/terra` in the shell (use the chosen dev port if not 5432). Alembic requires this explicit variable; it does not load the Flask .env file. Never commit credentials.
5. On a new disposable database, run `python -m alembic upgrade head`. PostGIS extension creation requires suitable DB privileges. No migration runs at Flask startup. Destructive downgrade is intentionally disabled.
6. Run `python -m unittest discover -v` and `node --test $(ls test-*.cjs | grep -v browser)`. With the migrated disposable database configured, set `TERRA_RUN_DB_TESTS=1` and repeat the Python suite; the synthetic integration test rolls back its transaction. CI is configured to run these checks on a fresh PostGIS service, not deploy.

## Actual verification

- Baseline: 21 Python tests passed; 67 standalone JavaScript tests passed.
- Sprint: 28 Python tests passed, 1 live PostGIS integration test skipped; 67 standalone JavaScript tests passed.
- Alembic offline SQL generation passed, including geometry, GiST index, constraints and review identity sequence.
- Live PostgreSQL/PostGIS migration and Compose runtime unverified locally: Docker and PostgreSQL executables absent. GitHub Actions configuration has not run.
- Browser suites blocked by missing Playwright Chromium executable and broken system Chromium launcher (missing binary). The JavaScript tests above are not browser tests.
- No deployment or data migration was attempted.

## Next increment

Review PR #33 and the outstanding autocomplete commits; verify the fresh PostGIS migration and test suite on CI or local Docker. Then design account/workspace authorization, evidence storage and provenance, privacy-preserving observation import/sync (including region geometry and opt-in), review permissions and revocable rewards. Only then wire the existing UI to authenticated APIs.
