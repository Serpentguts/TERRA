# Sprint 01.6 — field privacy and evidence hardening

**Review only.** Target `feature/feed-cards`, based on
`56b411c685028486dfd4d931525ceb068517042a` (merged Sprint 01.5).
Do not merge into main, deploy, or start Sprint 02 from this candidate.

## What changed

| Risk | Remediation |
| --- | --- |
| Privacy was taken from the current session at review time | Each captured draft stores its own privacy. Missing legacy privacy is treated as Hidden. Ending another session or reloading cannot change it. Changing a draft's privacy is persisted; new Hidden captures do not retain GPS or invoke device geolocation. |
| Field capture automatically used external identification and location APIs | External plant-photo/species analysis and rounded nearby lookups are separate unchecked, explicit session choices, snapshotted per draft. Device location is also opt-in. Hidden always overrides nearby consent. Old drafts with missing consent never acquire it from a new session. Hidden/unauthorized nearby details are suppressed on review and approval. Field-to-Record handoff cannot trigger the ordinary form's existing auto-identify preference. |
| Approval could discard a draft before its photo was actually stored | Both inbox approval and full-form handoff stage a photo, verify the IndexedDB write, then commit the journal record, and only then remove the draft. Failed photo writes, journal writes, or cleanup retain the draft. A stable draft ID and deterministic photo IDs allow unchanged retries without new observations or duplicate photos. Full-form edits can be canceled by removing the preview; the draft remains. |
| Flask served arbitrary repository files except a suffix blocklist | Explicit runtime asset allowlist; default Flask static route disabled, symlinks to private files rejected. Root anchored to the app directory. Tests exercise runtime assets and synthetic private backup files. |
| Offline resume could miss an online event during active work | Remember a pending run request and restart once after the worker exits. Refresh the inbox from committed draft storage after the worker writes. |

## Verification and integration

- Run Python with warnings visible: `python -W default -m unittest discover -v`.
- Run all standalone JavaScript unit scripts and browser scripts against local Flask.
- Run `test-field-browser.cjs` three times, including offline wait/resume.
- Run `test-field-privacy-browser.cjs`: hidden GPS/device suppression, session and reload isolation, independent consent, unchanged retry after simulated photo/journal/cleanup failures, full-form recovery, global auto-identify override, inherited draft fail-closed behavior.
- Confirm `git diff --check` and patch application against the exact base in an isolated worktree.
- On Windows independently run the same tests on the review branch. Use test fixtures only; do not clear browser storage, change user data, or alter the preserved foundation branch.
- Open a draft PR targeting `feature/feed-cards`. Review and reconcile the outstanding inherited PR separately; do not bypass the integration gate.

## Remaining risks and explicit limits

- **Hidden means no capture of new location and no use/disclosure of hidden coordinates.** An existing draft created with GPS (including a legacy draft) retains that historical GPS locally when hidden; this intentionally preserves user evidence rather than silently deleting it. Approximate drafts may hold precise GPS in local draft storage for review while the journal uses an area and permitted nearby requests use rounded coordinates. User-entered notes and image content can independently reveal place.
- Consent is captured per session and per draft in browser storage. It does not revoke previously transmitted requests or provide private inference, encryption, cryptographic attestation, or server-side access control. The existing manual external agent and explicit iNaturalist publication paths remain separately available.
- The journal and photos are separate browser stores. This is a staged, retry-safe workflow rather than a single atomic transaction across stores. A failed journal write can leave a staged photo anchored to the draft ID. If a conflicting record already exists, stop and reconcile rather than overwrite. Concurrent independent tabs remain a future consistency concern.
- Photos are existing resized, metadata-stripped browser copies, not byte-identical archival originals. Photo backups, hashing, provenance manifests, focus stacking, and micro/field/macro verification remain future scope.
- No real iNaturalist post, live analysis, deployment, or migration was required for this patch; external services in relevant browser regressions use mocks.

### Verification result (2026-12-21, Pacific time)

Isolated Linux review checkout, Python virtual environment, Chromium 158/Playwright, loopback Flask; synthetic fixtures, no live iNaturalist publication.

| Suite | Passed |
| --- | ---: |
| Python unittest | 25/25 |
| JavaScript unit | 69/69 |
| Browser scripts | 21/21 |
| Total (counting each browser script once) | 115/115 |
| Field-session offline regression, consecutive final runs | 3/3 |
| Python resource warnings | 0 |

The initial Chromium 152 launch failed in the test environment; Chromium 158 completed the verification. An early regression test exposed the hidden full-form map requirement, fixed in this candidate. The final expanded privacy/evidence test passed with simulated storage and cleanup failures. The Windows checkout is not mounted here; verify its preserved local foundation commit and stashes independently before integration. No remote branches or Windows files were changed.
