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

## Windows development setup

Use PowerShell in the repository root. The local-only UI needs Python and `requirements.txt` alone. For the full review use Docker Desktop with Linux containers, Python 3.13, Node.js and npm. Reuse an existing virtual environment if present.

```powershell
if (!(Test-Path .venv\Scripts\python.exe)) { python -m venv .venv }
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements-foundation.txt
& $py -m pip check
npm.cmd install --no-save --package-lock=false playwright@1.66.1
.\node_modules\.bin\playwright.cmd install chromium --only-shell
```

Keep configuration private. For a **new** development volume only, the following creates a local file with a random URL-safe password. For an existing volume, reuse its original credentials. Changing the file does not reset a database password. Keep an existing `.env` intact and add missing settings privately using `.env.example`. Use URL encoding for special characters in the connection URL. Never print or commit the file.

```powershell
if (!(Test-Path .env)) {
    $pw = [guid]::NewGuid().ToString('N')
    New-Item -ItemType File -Path .env -Value "TERRA_DB_PASSWORD=$pw`nTERRA_DATABASE_URL=postgresql+psycopg://terra:$pw@127.0.0.1:5432/terra`n" | Out-Null
    Remove-Variable pw
}
```

Compose reads `.env`. Alembic requires an explicit shell variable. This example expects one unquoted URL for the standard local development port. Check the target before running migrations. The database role needs permission to create PostGIS. Preserve the named volume. Destructive downgrade is disabled.

```powershell
docker compose up -d --no-recreate --wait db
docker compose ps
$env:TERRA_DATABASE_URL = ((Get-Content .env | Select-String '^TERRA_DATABASE_URL=').Line -split '=', 2)[1]
if ($env:TERRA_DATABASE_URL -notmatch '@127\.0\.0\.1:5432/terra$') { throw 'Check development database target' }
& $py -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $py -m alembic current
$env:TERRA_RUN_DB_TESTS = '1'
$env:PYTHONUTF8 = '0'
& $py -W default -m unittest discover -v
node --test (Get-ChildItem test-*.cjs -Exclude '*browser*').Name
```

Run each check independently and inspect its exit status. Live tests use synthetic rows and roll back. PostgreSQL sequences can advance. Use a dedicated development database. Without the opt-in flag the five live tests skip. See [Sprint 01.7 migration safety](SPRINT-01-7-MIGRATION-SAFETY.md) for the temporary schema fixtures and Windows results. Playwright is required even for the non-browser command because Node loads the shared screen helper.

In a separate terminal run `.\.venv\Scripts\python.exe server.py` on loopback port 8080. Open [TERRA](http://localhost:8080/) and keep the existing browser profile and origin for your own journal. Chromium tests use isolated contexts. Run the following in the first terminal.

```powershell
$browserFiles = (Get-ChildItem test-*browser.cjs).Name
foreach ($run in 1..3) {
    node --test --test-concurrency=1 $browserFiles
    if ($LASTEXITCODE) { throw "Browser run $run failed" }
}
```

Serial execution limits Windows memory pressure. The tests keep their original assertion deadlines. Use `docker compose stop db` when finished to retain data.

## Stabilization and verification

The worker retains its active draft across IndexedDB refreshes. The field test forces a refresh during identification and checks offline waiting and recovery. The upload test checks JPEG bytes and form contents independently of random multipart separators. Windows markup reads use explicit UTF-8. Verification ignores blank evidence references.

On 2026-12-21, Python passed 30/30 including 2 live PostGIS tests. Node passed 67/67 non-browser checks. Chromium passed 19/19 in each of three consecutive runs after the fixes, with no skips. The earlier exploratory browser run passed 18/19 before the multipart assertion correction.

Verified on Windows with Python 3.13.14, Node 26.15.1, npm 11.21.3, Git 2.56.0.windows.2, Playwright 1.66.1, Docker 29.10.2, Compose 5.8.1, PostgreSQL 16.4 and PostGIS 3.4.3. The Python environment used Flask 3.1.3, SQLAlchemy 2.1.10, Alembic 1.20.1, psycopg 3.3.10 and GeoAlchemy2 0.21.0.

See the [closure report](../SPRINT-01-CLOSURE.md) for timings, known limitations and merge scope.
