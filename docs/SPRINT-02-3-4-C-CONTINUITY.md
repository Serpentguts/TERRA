# Sprint 02.3.4 C | Synthetic portability and recovery continuity

The ratified evidence.4 baseline has 24 model-level, 31 partial and 5 deferred cases. Part B records the E55 and E57 corrections. At C.1 the provisional assessment was 23 model-level, 33 partial and 4 deferred. Independent re-review of 609823f and the v0.2.0-evidence.5 annotation establish 25 model-level, 31 partial and 4 deferred. The threat model retains the normative scenarios.

## Operating boundary

Use ContinuityGate explicitly with one synthetic principal and workspace, separate role capabilities and a disposable test engine. See test_continuity.py for the executable setup. This opt-in subclass has no application route. It freezes a ready cohort before relocation. Resolve outstanding operations, leases, claims, orphans and streams first. Continue using the same logical assets, versions, transformation lineage and policy authorities. A replica grants no access.

* Seal the cohort and verify its manifest and allocation ledger. Charge each version on each replica separately. Keep transient quarantine local and charged once. Only generated derivatives can move or undergo repair. Keep at most three sets including the active one. Older copies remain private and charged. There is no implicit reclamation.
* Enter migration, stage privately, inspect and publish against the unchanged authority vector. Mapping changes advance M. Recovery supersedes migration. Restrictions and holds stay with the logical records. Arbitrary restoration of an old serving map cannot authorize delivery.
* A sender restart discards its cursors. Timeout releases no slots. Require independent drainage or fencing evidence for the exact admission in the current recovery epoch, then attest and reconcile. Preserve the byte charge on lost replies. Previously admitted data can still arrive.
* Restore a stale inventory index only from a surviving trusted checkpoint with matching surrounding authority. Fence prior work. A missing or damaged derivative requires a verified surviving source, exact target, independent inspection, maintenance authorization and a valid resulting inventory. Consult history after an ambiguous reply. Fail closed on missing authority, multiple unresolved losses or competing changes. Release requires two fresh approvals on the same vector.

## Evidence and limitations

E58 advances to model-level through test_e58_both_slots_and_sender_restart covering two admissions, stale sender, timeout, wrong proof, lost reply, channel restart, replay, byte conservation and renewed authority. The witnesses are simulated.

E59 stays partial. The index, single-copy repair, stale proof, conflicting inventory, quarantine, hold and double-loss tests exercise guarded recovery. This lab does not integrate a complete Part B disposal and credit cycle with independent remote inventory reconstruction.

E60 advances to partial. The recovery and ordered restriction tests cover superseded publication, witness disruption and sender fencing. Full disaster restoration across independently durable systems remains open. E13, E40, E42 and E48 retain partial status. E43 and E47 return to model-level for the combined synthetic gate. Other classifications carry forward from ratification.

## C.1 checkpoint correction

The missing dataclasses.replace import caused a NameError after a witnessed registry update and masked Unknown on lost replies. Restore the existing checkpoint advance for executing, object creation and external acknowledgement. A database receipt permits reconciliation without another write. An identical retry cannot authorize a new effect after withdrawal. The three test_checkpoint cases failed before the import and passed afterward. The earlier suite totals below describe C only.

The cells can fail and restart separately under one serialized Python supervisor. Its retained authority history and witnesses must survive. Simultaneous rollback of every authority is outside the model. PostgreSQL supplies existing catalog and association transactions only. It does not persist the simulated replica ledger or atomically coordinate providers. No new migration, real parser, physical disposal, production durability or external sender guarantee is implied.

Retain LOW-01, provisional processing windows and limits, bounded replacement capacity, provisional 90-day receipt retention and every inherited production gate. Production needs independently durable restriction history and recovery witnesses, separate operators, provider inventory and fencing proof, physical retention and deletion verification, resource enforcement and separate security review.

## Verification

At efa4aca, Python discovery passed 347/347 including 16 continuity and 5 live PostGIS tests, with zero ResourceWarnings. Disposable empty and seeded databases passed two upgrades to head and drift checks. The seeded upgrade from 0006 preserved 17 populated tables including 8,500 spatial reference rows. The unchanged frontend passed 94/94 JavaScript tests and 23/23 Chromium scripts including 28/28 integrity cases. Frontend verification started at 37c07b6 before the Python-only quarantine correction.

## Independent C.1 closure recorded in Sprint 02.3.5

E43 recovered one generation without inferred commit across both 16/16 acknowledgement-loss matrices. E47 preserved the attempt checkpoint across identical retries, denied stale effects after expiry, grant rotation, recovery, unrelated state change or withdrawal, and reconciled a witnessed receipt without another write. Retirement required release. These checks establish simulated behavior only. The independent regression run passed 350 Python including five live PostGIS, 94 JavaScript and 23 Chromium scripts including 28 integrity cases. [Post-merge CI](https://github.com/Serpentguts/TERRA/actions/runs/52682184686) confirmed the regression floor at evidence.5.

## Coverage by acceptance ID


* Model-level (25) E21, E22, E27, E34, E35, E36, E37, E38, E39, E41, E43, E44, E45, E46, E47, E49, E50, E51, E52, E53, E54, E55, E56, E57, E58

* Partial (31) E01, E02, E03, E04, E05, E06, E07, E08, E10, E11, E12, E13, E14, E15, E16, E18, E20, E23, E24, E25, E26, E28, E29, E30, E31, E33, E40, E42, E48, E59, E60

* Deferred (4) E09, E17, E19, E32
