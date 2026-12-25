# Sprint 01.9 final corrective verification

Base commit 71ce4a904b7d154ae683da1b70f97d0322886348 on PR #38.

## Reproduction and correction

Two tests ran in memory before any source edits. Both failed on the base and passed after correction.

- During a paused photo encode, an unchanged inbox refresh replaced the card. Approval saved zero records. Approval now reads the currently rendered controls by draft ID and compares them with the initiating snapshot through the journal write. The corrected case saves exactly one record and photo and removes the draft. A third regression confirms that changed text on a replacement card blocks the write.
- When a newer save completed but draft deletion failed, approval from an older tab removed the retained draft. Recovery now compares the initiating revision, content and attempt token before accepting an existing receipt. The current tab can complete cleanup without changing the journal. Both direct and full-form cleanup carry the expected snapshot into the final read. The draft transaction still checks revision, content and token before deletion.

## Windows results

- Python 42/42 with zero ResourceWarnings, including 5/5 live PostGIS tests.
- Disposable PostgreSQL 16.4 with PostGIS 3.4.3 and default search path. Initial and repeated Alembic upgrades reached 0001_foundation. Drift checks passed before and after tests. The application drift test detected and rolled back a deliberate discrepancy. All 8,500 spatial reference rows remained intact.
- Node 72/72 including the screen helper.
- Chromium 23/23 scripts sequentially without retries on an isolated loopback port. Integrity suite 28/28 including the three new cases, zero skipped. External publication disabled.

## Limits

The browser stores journal and photo data separately. Interruptions can still require receipt recovery. Forced shutdown can lose unsaved edits. Older receipts without a recorded revision retain content and token checks. Only Chromium was exercised. Hosted CI for this increment requires publication and remains pending.