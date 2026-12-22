# Sprint 01.6 stabilization — interrupted field saves

**Technical-review candidate only.** Do not merge, deploy, or begin Sprint 02.

## Base and preservation

The cloud candidate is based on the original Sprint 01.6 patch commit
`8f0fe49605556a9f2d7786142f2c898df6c3077c` (tree
`c8127e1339f9d809302d46c271be9ac32de72b02`). The Windows review reports the equivalent patch applied as
`0246ac3f0dc4af0b3269338610a711a941252cff`. Commit hashes can differ when using git am.
**Before applying this incremental patch on Windows, independently verify that the reported Windows commit has the expected tree.** If not, stop and reconcile the diff; do not force apply.
The eventual integration target remains `feature/feed-cards` at the reviewed base `56b411c`.

The changes were made in a separate cloud checkout. The Windows foundation branch at
`3191684`, existing stashes, nested repositories, user data and backups were not accessed or modified by this stabilization pass.

## Review findings and corrections

| Finding | Correction |
| --- | --- |
| High: notes or other form edits could be lost during asynchronous photo storage | Snapshot all form inputs, map selection, taxon, privacy, photo association and project selection. Before the journal write and synchronous form reset, compare the current state, and if changed, retain the active form and original draft with a clear retry message. Source-inbox changes are also checked. |
| High: explicit discard after journal failure left a staged photo | Delete a verified staged row before removing its draft. Check the complete validated journal, including Trash, immediately before removal. Failed/unreadable storage is not absence of a reference. Keep the draft if cleanup cannot be verified or committed; never sweep arbitrary orphan rows. Older unmarked rows require byte-for-byte agreement with a re-encoded copy of the source draft before deletion. |
| Medium: cleanup retry after full-form save conflicted with inbox record | A local receipt records the normalized form/journal record, source draft state and unique photo-write token before staging. Verification requires the current journal record, source state, exact photo key, token, and nonempty photo blobs. On recovery, only delete the confirmed draft; never rewrite the record/photo or post again. Changed records, drafts or mismatched evidence fail closed. |

Field approval, full-form save and discard share a per-draft lock, including cooperating tabs using Web Locks. Draft receipt writes and deletions validate the current source in an IndexedDB transaction. No external data access or automatic consent changes were added.

## Regression coverage

Run the new `test-field-stabilization-browser.cjs` against loopback Flask. It:
- pauses photo encoding, changes field notes/name mid-save, attempts simultaneous draft discard in a second tab, then verifies that the old save is rejected and the newer notes can be saved exactly once;
- simulates journal-write and staged-photo deletion failures, verifies retry, protects unrelated evidence, and refuses cleanup when journal storage is corrupt;
- tests deletion of a matching historical unmarked stage, and preservation of photographs referenced by a Trash record;
- interrupts draft deletion after a full-form save with distinct notes, reloads, rejects a mismatched evidence token, then verifies cleanup-only recovery while journal/photo writes are deliberately blocked.

Also rerun the existing consent/privacy browser test, all Python and JS unit tests, all browser scripts and the offline field-session test three consecutive times. Test only synthetic fixtures.

## Residual risk and scope

- This is a verified staged workflow, not a single atomic transaction spanning localStorage and IndexedDB. Per-draft locks cover cooperating field operations, not an unrelated concurrent journal import, retention operation, older client version or deliberate storage manipulation. Staged-photo deletion in contexts without Web Locks fails closed; use localhost or a secure supported browser.
- Historical evidence with no matching receipt or verified unmarked photo is not silently deleted. A pre-existing orphan whose draft is already gone cannot be safely attributed automatically and requires separate explicit review. Corrupt or mismatched receipts, journal records or photos are retained for reconciliation.
- The receipt is local consistency evidence, not cryptographic attestation, encrypted storage or byte-identical original-photo preservation. The source draft and receipt are browser-local. New form edits are preserved in the active form on interrupted save; users must retry before navigating away or reloading. Ordinary non-field saves and separate project membership/Trash retention policies are unchanged.
- No real external analysis, iNaturalist publication, deployment, migration or new sprint work was performed.

## Windows integration gate

Create a separate stabilization review branch from the verified Windows Sprint 01.6 commit, apply the incremental patch, verify its tree and run the complete suites. Require zero resource warnings and three consecutive field-session runs, repeat the new fault-injection regression, and re-review the complete diff versus `feature/feed-cards`. Preserve the pinned foundation, existing stashes, nested repositories and data. Stop for integration approval; no push or merge.

### Cloud test evidence (2026-12-21, Pacific time)

Isolated Linux checkout; Python venv, Flask on loopback, Playwright/Chromium 158. Synthetic evidence, mocked/blocked external services.

| Suite | Passed |
| --- | ---: |
| Python unittest | 25/25 |
| JavaScript unit | 69/69 |
| Browser scripts (including the new stabilization regression) | 22/22 |
| Total, each browser script counted once | 116/116 |
| Final consecutive offline field-session runs | 3/3 |
| Python resource warnings | 0 |

All 19 other browser scripts passed in the broad regression run. The three affected field scripts were rerun after the final status-message clarification; the field-session script passed three times. Python and JavaScript unit suites were rerun on the final source. The first new regression run reached its substantive save assertions but identified default map-tile requests in the test harness; the fixture was set to the bundled offline Outline map and the expanded regression passed. The Windows verification and independent technical re-review are still required.
