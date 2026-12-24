# Sprint 01.8 — Data integrity and privacy hardening

## Review scope

Local branch `review/sprint-01-8-data-integrity` starts at PR #33 source `9668b687032fc2a2f9b616888a3891aff733d996`. The PR #33 final integration review is the findings register. This is a local remediation candidate. The successful Sprint 01.7 hosted run covers the base only.

## Findings and disposition

1. **Cross-tab drafts.** IndexedDB reads the current revision and receipt token in the same read/write transaction as each replacement. Only ingestion adds a draft. Older rows start at revision zero. Draft updates share the per-draft Web Lock with approval and discard when supported. Missing and changed records cause a conflict. Copy local edits before explicitly loading the latest version. Worker completion cannot insert a missing record.
2. **Unsaved changes.** Ordered writes coalesce typing and preserve local values through inbox refresh. Failed writes show a warning and retry control. Edits remain in memory until storage succeeds. A browser crash or a forced close can still lose unsaved text. A failed privacy change cannot change the stored version until retried. Save it successfully before using a second tab.
3. **Evidence.** The ordinary form encodes all selected views (up to six) before a single IndexedDB batch. A recovery receipt on the first photo holds the proposed journal record until the journal commit succeeds. A project failure leaves the journal record and its photos available. Use Journal to recover a pending save, then link the existing record to a project. Field approvals retain the separate draft receipt and cleanup checks. JSON backups still exclude photos. Keep originals. There is no cross-store transaction. Interrupted saves can leave sensitive pending data on this device. No general orphan cleanup is performed.
4. **Map privacy.** Location and project pickers begin on the bundled outline, independent of the public example map preference. Selecting an online map explicitly shares the viewed area with the tile provider. Field handoff resets the picker. Hidden suppresses any earlier GPS in the local field draft without erasing original evidence.
5. **Publication.** Both live gates remain off by default. Confirmed upstream creation returns an ID and attachment count even after an attachment error. A local receipt supports link recovery and explicit retries of the remaining photos against that ID. The upstream token must authorize the operation. Check iNaturalist first because an interrupted attachment response may represent a successful upload. Uncertain creation blocks automatic resubmission and requires manual reconciliation. Only the first four photos can be published through this path, with confirmation if more exist. Receipt state is browser-local and excluded from backups. Tests use mocks only.
6. **Exports.** Generalization keeps full cells within geographic bounds. A manual identification or unsupported GBIF match does not gain a GBIF attribution. Exact geography remains opt-in.
7. **Network exposure.** Keep the development server on loopback. Before broader exposure require authenticated access, request quotas, secret and coordinate redaction, token lifecycle controls, secure transport and a reviewed live-publication flow. No live service was used for verification.
8. **Mandatory Sprint 02 requirements before database write APIs.** Derive owner identity from authentication. Authorize every object operation and reviewer role. Compare normalized payloads atomically for each owner/client key. Identical retries must return the original ID and changed payloads must conflict, including changes to privacy or coordinates. Require a separate authorized, version-checked privacy update, clear exact coordinates when restricted and prevent disclosure by reads, exports and stale retries. Require explicit consent for restoring exact location. Verify evidence ownership and integrity, define reward reversal policy, and test concurrent retries, cross-owner denial and reviewer permissions. The internal service currently returns the original ID on conflicting retries. These requirements remain unimplemented and no new database endpoints were added.
9. **CI and reproducibility.** The workflow now checks 23 scripts, including the 22 existing ones, sequentially without retries. Node includes the screen helper in its count. Python dependencies remain ranged. Some inherited tests reveal screens using a helper. The new browser cases use isolated contexts and intercept external requests. Additional browser engines and a hosted rerun remain outstanding.

## Verification

The eight initial Chromium cases failed on the base for stale hiding, discarded-draft recreation, simultaneous edits, quota recovery, map requests, partial project writes, failed photo storage and truncation at four images. Both new export tests and the failed attachment receipt test also reproduced their defects. Further cases cover interrupted transactions, stale discard, recovery after reload, invalid resume IDs and uncertain publication. Existing save tests wait for the form busy state to clear and field tests wait for verified draft handoff. No timeouts or existing assertions were relaxed.

- Python on Windows with resource warnings enabled and live tests opted in passed 42/42, including five live PostGIS checks. Zero skips and zero resource warnings.
- Fresh temporary PostgreSQL 16.4 / PostGIS 3.4.3 with the default search path. Initial and repeat upgrades reached `0001_foundation`. Alembic detected no drift before or after testing. All 8,500 spatial reference rows remained and all four application tables were empty. The disposable container stopped and auto-removed.
- Node passed 72/72 with zero skips, including the screen helper.
- Chromium on Windows passed 23/23 scripts sequentially in the final uninterrupted run, including 14/14 integrity cases. Three additional field-session script runs passed consecutively. The initial full run passed 21/23. test-next-ui-browser.cjs and test-ui-browser.cjs read the journal before asynchronous photo storage completed. Both now wait for the same form busy signal before their original assertions. The existing service on port 8080 was left running. Local verification used an isolated single-threaded Werkzeug server on an ephemeral loopback port and passed scripts to Node on stdin with the port substituted in memory. The CI workflow uses port 8080 and direct script invocation.

For local verification use the setup in [Foundation Sprint 01](FOUNDATION-SPRINT-01.md) with a disposable database. Do not set live publication flags. Run from the repository root with the Python environment activated. On Windows PowerShell use the following commands in order and check each exit status. Start the test server in a separate terminal for the browser loop. Ensure port 8080 belongs to this checkout.

```powershell
$env:PYTHONUTF8 = '1'
$env:TERRA_RUN_DB_TESTS = '1'
$env:TERRA_INAT_POST_ENABLED = '0'
python -m alembic upgrade head
python -m alembic upgrade head
python -m alembic check
python -W always::ResourceWarning -m unittest discover -v
python -m alembic check
node --test --test-concurrency=1 (Get-ChildItem test-*.cjs -Exclude '*browser*').Name
# Separate terminal with publication disabled
python server.py
# Test terminal
$scripts = @(Get-ChildItem test-*browser.cjs | Sort-Object Name)
if ($scripts.Count -ne 23) { throw 'Unexpected suite inventory' }
foreach ($script in $scripts) {
    node $script.FullName
    if ($LASTEXITCODE) { throw $script.Name }
}
```

## Local review decision

**GO for corrective review. Hold integration into main.** The final local checks cover code and tests through `7c8046210eb6dad0628e0796a2c3e5f7f2260327`. Require a fresh hosted run on the proposed source and explicit integration approval. PR #33 still points to the original source until a separate approved integration. No hosted CI or deployment was initiated here.

| Local commit | Scope |
|---|---|
| c8464e6 | Draft revision checks, unsaved recovery and CI coverage |
| 42f0bad | Picker privacy, export bounds and identification provenance |
| a0df220 | Evidence-first save and recovery receipts |
| f91cf20 | iNaturalist partial publication handling |
| 740e53e | Shared locks, consent revalidation and interruption tests |
| 7c80462 | UI completion checks |

## Independent PR #37 receipt-safety review

Reviewed the published candidate `2681941cce0947b9e3a0c4bc23f3d3e8e6cdfa69` in a separate checkout. A stale recovery button could recreate a journal record after its receipt was consumed, its Trash retention expired, and its orphaned photo cleanup failed. The synthetic browser regression reproduced the resurrection on the published candidate.

The correction requires a current matching receipt (including the photo count) for recovery, and for any ordinary photographic retry that would create a missing journal record. A retry may still reuse an unchanged existing record after a project membership failure. The IndexedDB read/write transaction serializes evidence validation, the synchronous journal write and receipt consumption across tabs; receipt consumption completes before success is reported. Added regressions for expired-record resurrection, competing recovery tabs, changed receipt counts, and legitimate project retries. Existing journal and photo formats are unchanged; no data migration or orphan sweep is introduced.

This is not a cross-store atomic transaction: localStorage and IndexedDB still have independent durability. A failure after journal persistence but before receipt consumption can leave a pending receipt. A browser can also lose unsaved edits on forced shutdown. Do not interpret receipt protection as full transactional journal storage; the future database API must retain the authorization and privacy requirements above. No live publication or persistent database was used during this review.
