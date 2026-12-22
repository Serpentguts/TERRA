# Sprint 01.5 — Inherited location and publication remediation

Review branch: `review/sprint-01-inherited`
Base: `feature/feed-cards`, commit `148978212e4d243f328a77fa36b571a5de3a4d57` (PR #33).
Review date: December 21, 2026.

## Changes

- R1: The iNaturalist payload now uses the existing journal location validator. Only valid `terra-geo-v1` points for exact privacy and regions for approximate privacy can supply location fields. Schematic grid locations, hidden locations, absent locations, unknown schema versions, invalid values, and privacy mismatches produce no coordinates or accuracy. Preview clearly labels schematic positions as not geographic. No record, map format, or storage key changes.
- Related browser regression: Existing saved journal records lacked the preview button on initial page load because app.js renders before field.js initializes. Journal rendering now creates the button and resolves the helper when clicked, including after reload. If the field module is unavailable, show a status message.
- R2: Flask rejects publication requests with HTTP 403 and error `posting_disabled` by default, before parsing the multipart data or calling publication code. The existing browser switch is not permission to publish. Leave the server's development-only `TERRA_INAT_POST_ENABLED` setting unset or off; live publishing is not approved.
- R3 (partial): The posting helper rejects hidden coordinates/accuracy and malformed geographic values before invoking any external service, including taxon lookup. Non-hidden coordinates must be a finite numeric pair within geographic bounds; optional accuracy must be numeric and at least 1 m and below 1,000,000 m. Invalid coordinate payloads no longer silently become partially specified published records. Non-hidden records with no location can still be previewed and can omit coordinates. This does not establish the provenance of arbitrary direct API coordinates or solve publication recovery.

Existing plant identification, field drafts, local/demo XP and terrarium experience, exports and backup behavior are unchanged by the intended remediation. Existing point accuracy and approximate-area center/uncertainty calculations are preserved; these are not measured accuracy guarantees.

## Verification

Environment: isolated Linux review worktree; Python 3.12.16 with Flask 3.1.3 installed to a temporary virtual environment; Node 24.24.0. No real observations or tokens, personal browser profile, publication, or external API calls were used. The temporary server was loopback-bound with publication disabled and its external HTTP helper overridden to block upstream requests. Browser mocks use synthetic records.

The ordinary Playwright Chromium installation was unavailable (CDN download HTTP 403 and preinstalled Chromium launcher had no binary). Browser testing used Playwright with a temporary npm-provided Chromium 152 headless runtime, an explicit executable path, and container-compatible launch arguments; no browser harness modifications are included in the repository. Test coverage is not a guarantee of identical behavior on Windows or Playwright's bundled Chromium.

- Before fix: focused test-field suite reproduced the schematic point conversion and hidden coordinate emission; focused Python route/coordinate tests failed on the original code (8 failed assertions across the 2 test methods).
- Before initial-render fix: focused browser test timed out looking for the missing preview button; source review identified app.js initial rendering before field.js loads.
- After fixes: **23 Python tests passed** (including mocked iNaturalist route and payload tests).
- After fixes: **70 standalone JavaScript tests passed** (including three new location regression tests).
- After fixes: **19/19 inherited browser scripts passed**, one full run. Includes test-field-browser.cjs, whose simulated publication is intercepted with a mock.
- New test-inat-location-browser.cjs: **3 consecutive passes**. It loads synthetic legacy exact/approximate, geographic exact/approximate, hidden and missing-location records in a fresh browser context, checks the actual preview and asserts no outgoing publication/request or record modifications.
- Git diff --check passed. Local application tests used the inherited branch only; Sprint 01 database migrations and live PostGIS tests were not rerun. Latest Windows stabilization commits remain unavailable.

Suggested verification in the user's environment: install the existing dependencies and Playwright's bundled Chromium; run `python -m unittest discover -v`, all standalone JavaScript tests and all documented browser scripts against an isolated local server with `TERRA_INAT_POST_ENABLED` unset. Use only synthetic or mocked data and no personal token.

## Remaining gates

- Review R1 and the default-off publication safeguard, then re-run on the user's stabilized Windows checkout and the exact integration candidate before merging. The inherited stack is not automatically approved for merge.
- R2 public-service authorization, abuse controls, HTTPS, rate limiting and deployment hardening remain out of scope; local-development mode only.
- R3 durable publication idempotency/recovery, authenticated ownership, taxon/date correctness and location provenance are not implemented. No actual publication is authorized. Large approximate regions may exceed the existing supported accuracy limit and must not be published without a reviewed location contract.
- R4 consent for external analysis, transient precise EXIF/device data and retention; R5 identity/reviewer/evidence trust and reward reversals; R6 explicit static root and security review remain open.
- Reconcile the separate original foundation and latest stabilized commits after this scoped inherited change. Run complete Python/JS/browser and live PostGIS validation on the actual integrated candidate.

No main merge, remote push, deployment, database change, browser-data migration, or Sprint 02 work is part of this remediation.
