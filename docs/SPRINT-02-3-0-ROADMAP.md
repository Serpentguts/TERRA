# Sprint 02.3.0.1 | Review decisions and implementation gates

**Ready for independent architecture review only.** No implementation approval implied.
Read the [architecture](SPRINT-02-3-0-ARCHITECTURE.md), [contracts](SPRINT-02-3-0-CONTRACTS.md)
and [acceptance register](SPRINT-02-3-0-THREAT-MODEL.md). Existing Sprint 02 gates remain cumulative.
An unresolved requirement keeps the corresponding capability disabled.

## Approved design direction and open decisions

Approved for architecture only. Use synthetic provider-independent adapters, immutable principal and workspace ownership, private sanitized derivatives and explicit sync. Preserve local originals. Original vault custody requires separate review. Prohibit cross-account and cross-workspace deduplication. Require zero acknowledged restriction loss and isolated restoration with independent reconciliation and dual release approval. Keep inference and blockchain disabled. Terminal receipt retention of 90 days is provisional pending governance, backup and retry requirements.

| Approver | Design direction | Remaining decision or consequence |
|---|---|---|
| Product and privacy | Private owner-only JPEG derivatives first, one live association per asset, explicit six-view selection and no automatic sync | Extra storage and manual recovery. No claim of original custody. Approve visible-content warnings, shared-device boundaries, sensitive species and precision rules before pilots. |
| Media and security | Service-mediated upload and read, immutable versions, isolated inspection, no global deduplication | Higher bandwidth and scanning costs. Set regional boundaries, total byte and compute budgets, timeouts, retention, grace, erasure and hold authority before selecting storage. |
| Operations and privacy | Independent recovery markers, restriction log and operation registry, separate credentials, dual release approval | An outage can stop delivery. Set maximum backup age, recovery time and loss objectives, checkpoint cadence, offline retry horizon and evidence of disposal across replicas. No acknowledged restriction may be lost. |
| Data stewardship and science | Versioned provenance, explicit unknowns, immutable inputs and separate scale-specific assessment | Approve vocabularies, calibration standards, original preservation rights, qualification and conflict rules. Defer raw vault, large imagery, sharing and inference. |

## Proposed increments after separate approval

| Increment | Smallest deliverable | Exit cases |
|---|---|---|
| 02.3.1 | Synthetic custody schema and policy only. Define registry, independent restriction markers, recovery epochs, generation and replica fencing, hold and deletion states. Build independently failure-injecting simulators before any upload. | E01, E14, E15, E18, E20, E21, E22, E23, E24, E27, E28, E29, E30, E34, E36, E37, E38, E39, E41, E42, E43, E44 as model contracts |
| 02.3.2 | Bounded simulated uploads, quarantine, verification and orphan accounting. Require the preceding gates before creating external test objects. | E02, E03, E04, E05, E06 staging, E23, E24, E25, E31 |
| 02.3.3 | Transactional membership, evidence-context consent, retraction and guarded delivery against independent simulators | E06, E07, E08, E11, E16, E21, E22, E26, E33, E35, E40 |
| 02.3.4 | Fenced disposal, retention, replica migration and isolated disaster drills | E10, E12, E13, E20, E27, E28, E29, E30, E34, E36, E53-E60 |
| 02.3.5 | Full synthetic integration, compatibility, shared devices and independent corrective review | E01 through E44 including E09 and E32. E17 and E19 require disabled-path checks only until separately approved. |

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

## Corrective traceability

The [contracts](SPRINT-02-3-0-CONTRACTS.md) govern transitions. The [architecture](SPRINT-02-3-0-ARCHITECTURE.md) governs custody and science. Test IDs refer to the [acceptance register](SPRINT-02-3-0-THREAT-MODEL.md). Model tests precede dependent services and must run again at their real synthetic boundaries.

| Finding | Required control | Cases |
|---|---|---|
| HIGH-01 | Independent marker ordering and per-effect admission | E11 E20 E21 E22 E36 |
| HIGH-02 | Hold precedence, final deletion and verified disposal | E10 E27 E33 |
| HIGH-03 | Independent operation states and witness recovery | E06 E16 E28 E29 E35 |
| HIGH-04 | Effective point and ordered membership consent | E07 E08 E26 E35 |
| HIGH-05 | Immutable work grants and final guarded authority | E01 E05 E23 E24 E29 |
| HIGH-06 | Model prerequisites before storage effects | E12 E18 E19 E21 E27 E28 E29 E30 E36 |
| MEDIUM-01 | Aggregate resource accounting | E03 E31 |
| MEDIUM-02 | Equality isolation | E25 |
| MEDIUM-03 | Account memory and device boundaries | E09 E32 |
| MEDIUM-04 | Minimum lineage after erasure | E14 E34 |
| MEDIUM-05 | Monotonic replica cutover | E13 E30 |
| MEDIUM-06 | Input profile and independent output inspection | E02 E04 E15 |
| MEDIUM-07 | Separate eligibility, human decisions and ledger corrections | E14 E17 E33 |

Before real exposure assign owners and dates for maximum admitted chunk size and stream count, authority quorum and failure domains, operation witness retention, legal preservation cutoff, erasure evidence, replication guarantees, measured recovery targets and independent sign-off procedures. Unresolved decisions block the affected capability. No implementation is authorized by this amendment.

### Entry amendment

[Authority decisions](SPRINT-02-3-0-CONTRACTS.md) and [extended cases](SPRINT-02-3-0-THREAT-MODEL.md) apply throughout. HIGH-07 maps to E37-E39 and E44, MEDIUM-08 to E40, MEDIUM-09 to E41. E42 and E43 extend ambiguous recovery. Test E40 policy in 02.3.1 before actual membership integration in 02.3.3. Recheck E42 and E43 against disposal and storage implementations when available. Production gates remain unchanged.
