# TERRA Sprint 01.5 — Integration preparation

Review date: December 21, 2026

## Verified refs and scope

- Base: feature/feed-cards, `148978212e4d243f328a77fa36b571a5de3a4d57` (PR #33). GitHub confirmed the branch still points to this commit, 22 commits ahead of main and 0 behind.
- Original remediation: `2b57942a4f661d6b11072de103610cf176e3e85a`, local branch review/sprint-01-inherited, tree `9fd341c9b6b0dc4f5a3c40ac9c15a24b9722f1a3`.
- This follow-up adds test synchronization, two test-resource cleanups, and this report. No additional production application behavior, storage schemas or reward logic changed. No earlier commits were rewritten.
- Windows reported that the original remediation was applied and its location regression passed. The inherited field-session test passed on retry and emitted two Python resource warnings. The Windows foundation/sprint-01 SHA `3191684` and Windows review-branch SHA are not independently visible in GitHub or this environment. The original cloud foundation checkout at `2a0372599031f27bd146707c3b5bfad16d72c9af` was not changed. Windows stash, nested repository and data are not accessible here and no operations targeted them.

## Investigation and fixes

### Offline field-session browser test

Source-level timing analysis: the batch-approval test waited for the journal record count to increase, but the app's approve function in field.js writes the journal first and then awaits photo storage, draft deletion and a reload. Starting the next photo while the preceding batch is still completing can overlap draft-state reloads. Group selection also triggers an async session write and reload, so a subsequent photo selection can read the stale active-session group if the test doesn't wait.

The test now observes that the approved batch has actually left the inbox, and waits for an inbox render after each group-selection action. This synchronizes with the existing asynchronous behavior rather than using arbitrary time delays, relaxing any expected results, or adding retries. The original offline-wait and online-resume assertions remain intact. Both the prior test's code and the supplied Windows observation identify a plausible timing window; a Windows-specific root cause has not been independently reproduced and the fix is not a claim that every real-user concurrency edge case is resolved.

### Python resource warnings

With Python tracemalloc enabled and ResourceWarning set to always, two warnings reproduced on the original remediation commit:

1. The static-file /app.js test at test_agent_api.py did not close the Flask/Werkzeug response wrapping an open file. Use the response context manager.
2. The oversized multipart image test creates a Werkzeug TemporaryFile-backed request input stream. Its rejected request/response remained unclosed. Explicitly arrange cleanup of the response and the request input stream.

After these two test-only changes the full Python suite passed, emitting zero ResourceWarning messages. Warnings are not filtered or suppressed. No production file-serving behavior or upload limit changed.

## Verification

Performed against the follow-up working tree in isolated Linux scratch, using synthetic data only. No authenticated external service, live iNaturalist posting, production database, or personal browser profile. Flask bound to loopback, publication disabled, and the shared upstream HTTP helper blocked. Browser fixtures intercept/mock relevant API calls.

| Suite | Result |
|---|---|
| Python discovery with -X tracemalloc=5 -W always::ResourceWarning | 23/23 passed, 0 resource warnings |
| Standalone Node tests | 70/70 passed |
| Affected field-session browser script | Three consecutive complete passes, without retry |
| All browser scripts | 20/20 passed, including field-session and location-preview regression |

Python 3.12.16 / Flask 3.1.3, Node 24.24.0, Playwright using temporary Chromium 152 headless executable (explicit executable path and container compatible launch flags). The Linux run is not a substitute for final Windows verification with normal bundled Chromium. No PostGIS tests were run on this inherited-only branch; production publication remains disabled. Repeat all affected tests and live PostGIS validation after the exact final integration candidate is prepared.

## Proposed pull request

Title: Sprint 01.5: repair inherited location integrity and stabilize regression tests
Head: review/sprint-01-inherited
Base: feature/feed-cards
Draft: yes (review only)

Review the full diff covering the initial location/publication remediation, preview button restoration, test fixes and docs. Keep the original foundation branch intact. Do not merge this PR automatically. It must target feature/feed-cards rather than main to avoid unintentionally carrying the inherited stack.

## Proposed integration sequence — each merge requires approval

1. Publish/review the remediation branch without overwriting any existing branch. If a Windows branch has an equivalent patch but a different commit SHA, compare content rather than force-pushing or rewriting history. Ensure the PR shows only the review changes against feature/feed-cards.
2. On the exact candidate, run Windows Python, standalone JS, all browser scripts and three consecutive field-session runs; require all tests green without retry. Audit the changes and get explicit approval for merging the remediation into feature/feed-cards.
3. Re-review the complete 22-commit inherited stack plus reviewed fixes in PR #33. Preserve history, existing application functionality and local storage. Merge PR #33 into main only after its own explicit approval.
4. Preserve the actual Windows foundation/sprint-01 closure ref at 3191684. On a separate integration branch based on that verified closure, merge the reviewed main into the candidate without rewriting the original branch. Resolve any conflict explicitly; review the narrowed foundation diff against main.
5. Run full integrated Python, standalone JS and browser checks, live disposable PostGIS migration/repeat migration and integration tests, with the original local-only frontend tested as well. Confirm exact candidate SHAs and CI before the separate foundation PR is approved.
6. Stop at the integration approval boundary. Sprint 02 is not authorized until the complete integrated main is approved and verified.

## Risk assessment

| Risk | Status / controls |
|---|---|
| Wrong schematic coordinates used as GPS | Remediated and tested; preview explicitly withholds non-geographic locations |
| Accidental iNaturalist publication | Server defaults off; simulated tests only; no live publication authorized |
| Browser timing | Candidate synchronization fix passed three runs and full suite; Windows retesting required |
| Python test stream warnings | Both source leaks addressed; zero emitted in Linux warnings-enabled run |
| Lost or rewritten work | Preserve Windows closure/stash/data, no force push, reset, merge or deletion; new review commits only |
| Scope creep | Staged PR targets feature/feed-cards; no direct merge to main |
| Production security, evidence, external-service consent and publication recovery | Still open as in prior reconciliation report; local-development review only |
| Migration and database compatibility | Must be revalidated on the exact integrated foundation; not claimed by inherited-only tests |

**GO:** review-only preparation, publish a draft PR if authorized and accessible, and validate the exact Windows review candidate. **NO-GO:** merge, deploy, enable live publication or begin Sprint 02.
