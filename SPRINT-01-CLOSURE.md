# TERRA Foundation Sprint 01 closure

**2026-12-21 · Local technical review · `foundation/sprint-01`**

**NO-GO for a direct merge to `main`. GO for stacked review against `feature/feed-cards`.** [PR #33](https://github.com/Serpentguts/TERRA/pull/33) was open, unmerged and had no submitted reviews when checked. Its 22 commits account for 83 files of changes relative to `main`. Merging this branch directly would take those changes with it. Review and reconcile the base first, then verify the resulting diff and CI before approval.

## Revision map

| Revision | Scope |
| --- | --- |
| `35c822a` | Local main and PR #33 base |
| `1489782` | PR #33 head and foundation starting point |
| `198e403` | Opt-in PostGIS schema and initial migration |
| `c175cfa` | Scientific review and XP services |
| `c4b7e2c` | Foundation tests, workflow and audit |
| `e12ed5b` | Field queue fix, upload assertions, evidence checks, Windows and CI fixes |

## Verification

[Windows setup and commands](docs/FOUNDATION-SPRINT-01.md#windows-development-setup) reproduce the local checks. The browser runs used Chromium headless shell, one test file at a time, against the existing Flask frontend on port 8080. Each row below represents a full invocation. The live tests are included in the Python count.

| Check | Passed | Failed | Skipped | Elapsed |
| --- | ---: | ---: | ---: | ---: |
| Python unittest with UTF-8 mode off and live DB enabled | 30 | 0 | 0 | 2.295 s |
| Node non-browser checks including screen helper | 67 | 0 | 0 | 1.689 s |
| Chromium run 1 | 19 | 0 | 0 | 131.661 s |
| Chromium run 2 | 19 | 0 | 0 | 131.617 s |
| Chromium run 3 | 19 | 0 | 0 | 151.359 s |

The documented Node command also passed 67/67 on a separate repeat in 1.901 s. The final three Chromium runs passed 57 file executions across 19 distinct files.

### What failed during stabilization

1. A draft worker held an object across a network request. A session or approval refresh could replace the inbox array with IndexedDB copies that still said `queued`. On a network failure the worker saved `waiting` on its detached object, leaving the UI waiting for a transition it could no longer render. The earlier intermittent run had no trace identifying which refresh fired. Forcing a refresh during the mocked request reproduced the stale queue deterministically before the fix. The worker now retains its draft through refreshes, and changing the active group updates the session without reloading all drafts. The test waits for approval cleanup, forces the overlap, rejects stale queue state, and still checks waiting, reconnection and recovery.
2. The first exploratory full run passed 18 of 19 files. The field regression passed. The upload test matched the letters `PNG` in a random Chromium multipart separator. The test now checks the two form parts independently of the separator, verifies JPEG opening and closing bytes, excludes the source PNG and checks for unwanted form fields. The three qualifying runs above started after this correction. No assertion deadlines were extended.
3. Two Windows file warnings were resolved by closing the multipart input and static response in the tests. The manifest and HTML fixture reads explicitly specify UTF-8. The final Python run reported no warnings. The workflow now installs the Playwright package required by the screen helper. Hosted Actions and browser testing on other engines remain unverified.

## Technical review

- **Migration and storage.** PostgreSQL 16.4 with PostGIS 3.4.3 ran on loopback. Alembic upgrade on the existing volume remained at `0001_foundation`. Offline SQL generation passed. Alembic reported no metadata differences for the four application tables including server defaults. Check constraint names, point SRID 4326 and GiST index were inspected separately. The migration requires extension privileges, never runs on Flask startup and disables destructive downgrade. This pass reused the migrated volume.
- **Observations.** The service requires an owner, client ID, group and name. Owner plus client ID identifies a retry. A conflicting payload returns the existing ID without updating privacy or other fields. Direct SQL permits null client IDs. Hidden and approximate records withhold exact points. Approximate regions are outside scope. Future dates block verification at assessment time.
- **Review and rewards.** Only a trusted reviewer can authorize verification through the service. Blank evidence references no longer count. A supported evidence kind and a nonblank reference still require independent provenance checks. Observation row locks serialize decisions and awards. Only the latest verified review qualifies for 10 development XP once per observation and policy version. A subsequent rejection does not reverse issued XP.
- **Additional database checks.** Separate synthetic transactions confirmed privacy and coordinate constraints, the composite review/observation foreign key, rejection of a superseded decision before any award and duplicate suppression across verified decisions. Rollback was verified. These are outside the automated counts.
- **Security and architecture.** Flask exposes no new foundation endpoints. Identity, authorization, evidence integrity and reviewer qualifications remain trusted-caller responsibilities. The local journal, IndexedDB photos, backups and demo XP remain independent. Default iNaturalist actions preview only. Third-party interactions were mocked in the relevant browser checks. Keep the development server and database on loopback.

## Scope and residual risk

The complete diff against `35c822a` covers 99 files including this report. The review inventoried all paths, screened added text for credential patterns, storage operations, HTML injection points and network calls, and manually examined the foundation code and selected higher-risk inherited paths. Three binary changes are JPEG test fixtures. No live credentials were identified. The matches reviewed were placeholders, mock data or isolated CI settings. Third-party libraries and binary assets received a scope review only.

The inherited work includes maps, API integrations, photos, journal export and deletion behavior, field sessions, game features and UI changes. An inherited field approval can still save the journal entry and remove its draft if photo storage fails. Treat photo retention under quota failure as a base review item. The earlier audit also identified two unmatched autocomplete commits. No patches were imported. Whitespace checks against main flagged inherited Leaflet CSS and license line endings only. The sprint diff against `1489782` passed.

No merge, push, deployment, volume removal, journal import or Sprint 02 work occurred. Existing stashed work and the untracked nested directory were left alone.
