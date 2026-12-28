# Sprint 02.3.0 | Review decisions and implementation gates

**Ready for independent architecture review only.** No implementation approval implied.
Read the [architecture](SPRINT-02-3-0-ARCHITECTURE.md), [contracts](SPRINT-02-3-0-CONTRACTS.md)
and [acceptance register](SPRINT-02-3-0-THREAT-MODEL.md). Existing Sprint 02 gates remain cumulative.
An unresolved requirement keeps the corresponding capability disabled.

## Decisions requested

| Approver | Proposal | Cost or consequence |
|---|---|---|
| Product and privacy | Private owner-only JPEG derivatives first, one live association per asset, explicit six-view selection and no automatic sync | Extra storage and manual recovery. No claim of original custody. Approve visible-content warnings, shared-device boundaries, sensitive species and precision rules before pilots. |
| Media and security | Service-mediated upload and read, immutable versions, isolated inspection, no global deduplication | Higher bandwidth and scanning costs. Set regional boundaries, total byte and compute budgets, timeouts, retention, grace, erasure and hold authority before selecting storage. |
| Operations and privacy | Independent recovery markers, restriction log and operation registry, separate credentials, dual release approval | An outage can stop delivery. Set maximum backup age, recovery time and loss objectives, checkpoint cadence, offline retry horizon and evidence of disposal across replicas. No acknowledged restriction may be lost. |
| Data stewardship and science | Versioned provenance, explicit unknowns, immutable inputs and separate scale-specific assessment | Approve vocabularies, calibration standards, original preservation rights, qualification and conflict rules. Defer raw vault, large imagery, sharing and inference. |

## Proposed increments after separate approval

| Increment | Smallest deliverable | Exit cases |
|---|---|---|
| 02.3.1 | Synthetic policy service, versioned custody records, additive migration and in-memory failure-injecting storage port. No routes. | E01, E14, E15, E18 |
| 02.3.2 | Reservation, budgets, staged transfer, verified generation, simulated isolated inspection and interruption recovery | E02, E03, E04, E05, E06 staging portion |
| 02.3.3 | Atomic attachment, exact command binding, rollback, restricted reads and retraction with simulated independent fences | E06, E07, E08, E11, E16 |
| 02.3.4 | Fenced cleanup, portable replica inventory, independent history simulator and disaster exercises | E10, E12, E13, E20 |
| 02.3.5 | Synthetic end-to-end recovery, account switches, boundary review and compatibility report | E01 through E16, E18, E20. E17 and E19 require disabled-path checks only until separately approved. |

Each increment needs independent corrective review. A fake inspector or journal cannot qualify a production provider. Full inference and multipart tests E17 and E19 precede their respective future capabilities. Leave real imports, review workflows, rewards, providers and release readiness under the existing [phase plan](SPRINT-02-0-CONTRACTS.md).

Carry forward the [reported regression floor](SPRINT-02-2-2-REMEDIATION.md) of 159 Python including five live PostGIS, 94 JavaScript and 23 uninterrupted Chromium scripts including 28 integrity cases. These are historical counts. Add proposed tests above that floor. Require zero resource warnings, repeated upgrades from empty and populated synthetic databases, clean Alembic drift checks, matching legacy fields, preserved PostGIS extension objects and no downgrade. Record exact head, environment, omissions and failures per increment.

## Mandatory before any production exposure

1. **Recovery before intake.** Deploy and independently review the marker and journal path outside the primary failure domain. Keep durable operation-key reservations before accepting work, reconcile outcomes by event ID and block reuse of ambiguous keys after loss. Retain minimal tombstones across every supported backup and resend window. Approve proposed 90-day terminal receipts, erase sensitive staging and prove exclusions from replicas, backups, diagnostics and dumps. Independent history must itself have tested backup, access separation and tamper detection.
2. **Restore before release.** Pass E12, E13 and E20 against the intended infrastructure with primary and outbox lost, stale media, failed marker service and a racing tail. Prove restore isolation, writer fencing, session revocation, permission reconstruction, hold enforcement, deletion reconciliation, private canary suppression and operator sign-off. Record measured recovery time, data loss and any missing bytes against approved targets. Missing authority means remain closed. Rehearse regularly and on provider, retention or schema changes.
3. **Identity and device.** Review maintained authentication libraries and provider separately. Require verified issuer and subject, one-time fresh proofs for linking and replacement, independent recovery and provider failure procedures, no email-based takeover, last-method protection, lock discipline for every writer, rotation, expiry and revocation. Disable synthetic fixtures in production. Prove secure cookies, origin isolation, CSRF protection, restrictive browser policy, session context, shared-device lock and account-switch behavior. No durable private client cache by default.
4. **Private operations.** Enforce least-privilege runtime, migration and worker roles, protected transport and stored data, managed secrets and recovery access, request limits and abuse controls. Test database, proxy, storage, parser and telemetry redaction, durable restricted audit, alerts, incident ownership and notification rules. Keep external destinations, map traffic, exports, inference and publication off without separate approval. No blockchain dependencies or custom cryptography.
5. **Command safety.** Preserve [sanitized failures](SPRINT-02-2-1-REMEDIATION.md), expiry checks before disclosures, minimal receipt selection, supported rollback classification, primary reconciliation and bounded retry. Validate failure classification against actual drivers and failover. Enforce additive migrations, no guessed legacy ownership and isolated forward repair. Require verified non-restorable exact-point staging or keep exact location off.
6. **Media and governance.** Verify private access policies, worker isolation, region, decoder safety, quotas, retention and secure destruction with actual provider conformance tests. Obtain informed import approval, separate local media preservation and accessible recovery UX. Before reviewer access require independent qualification, assignment, owner consent, conflict escalation, expiry and appeal controls. Before rewards require separate decision applicability, ledger idempotency and reversal accounting. No automatic verification from presence, integrity, model output or prior awards.

### LOW-01 remains open

The inherited SQLAlchemy restriction at terra_foundation/db.py 24-35 and observation_store.py 265 still applies. Changing engine.echo to True or debug after construction can wrap the logger and make the filters check raise AttributeError before queries. This is a fail-closed configuration issue. Use build_engine unchanged, parameter hiding and the dedicated emitting-logger filter with ordinary logging levels. Do not enable echo, replace the logger, use literal private SQL or assume the filter covers external instrumentation. Before broadening support, explicitly reject incompatible configurations or verify the underlying protected logger, then retest DEBUG handlers and sanitized startup errors across supported versions. No logging change in this plan.

The original [threat model](SPRINT-02-0-THREAT-MODEL.md), [identity requirements](SPRINT-02-1-IDENTITY.md) and [observation restrictions](SPRINT-02-2-OBSERVATION-STORAGE.md) continue to apply. Require a separate release decision with evidence, named risk owners and deadlines. No production access follows from approval of this design.
