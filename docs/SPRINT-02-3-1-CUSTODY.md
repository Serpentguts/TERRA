# Sprint 02.3.1 | Synthetic custody review candidate

Parent amendment dcd56b29916f166e80c6c05c6a0bb052e793c33b follows 786349463c43fe620fcc8c5b9319495dfb5b1946.
Read the [entry contracts](SPRINT-02-3-0-CONTRACTS.md), [cases](SPRINT-02-3-0-THREAT-MODEL.md) and [production gates](SPRINT-02-3-0-ROADMAP.md).

## Scope and trust boundary

0006_synthetic_custody adds three tables and statement triggers. One placeholder per immutable generation and one generation per asset in this increment. Composite ownership and classification checks reject substitution. No legacy enrollment, media, observation links, review or reward writes. The synthetic fixture catalog checks both workspace ownership and explicit register or inspect permission under existing session guards. It seeds opaque IDs only. Do not retry fixture seeding on unknown outcome. No route or job uses this module.

The catalog and simulator are separate test components. The simulator does not coordinate real SQL transactions. Each Cell has its own image, outage switch and lost-response injection. A single process lock serializes model transitions. Tests restart cells at explicit barriers, with immutable checkpoint identities and a separate simulated surviving anchor. All heads are compared, even for unrelated scopes. A stale cell blocks progress until the latest image is supplied. Recovery allocates R before reopening, supersedes migration and requires independent fresh approvals. Cutover advances M. No partial ticket refresh. Frames already admitted can finish after restriction, with two synthetic unit chunks outstanding at most.

Trusted test drivers supply proof of abort, hold and administrative decisions, grants, normalized fixture terms and recovery images. Tokens, trusted clock, operator names, attestations and snapshots are synthetic. No adversarial modification of process memory is modeled. Checkpoint and witness publication inside one transition is assumed atomic. Independent registry, symbolic object and database writes have separate barriers. No consensus, actual replica copy, durable WAL reconciliation, automatic repair of missing images or durability against loss of all witnesses. Unresolved work may remain blocked. Recovery safety is favored over liveness. The registry conservatively rejects unproven retries. The revised simulator shares scoped reservations across actions. Tests use symbolic IDs. No production operation API or shared cross-domain key service.

Replacement is two commands. The model simulates prior removal by an independent marker, followed by a new synthetic approval binding ordered terms and the resulting snapshot. It exercises admission only. Actual observation resolution, geometry and single-use consent persistence are future integration gates. Hold decisions and disposal confirmations are simulated state transitions with no physical deletion. Classification and parent references do not establish capture authenticity. Scientific decision and reward pathways remain separate.

## Acceptance evidence

M means a model or fixture check ran, limited to the stated boundary. P means a subset ran. D means deferred. No row certifies production behavior. The [full register](SPRINT-02-3-0-THREAT-MODEL.md) remains binding. Gates below identify the next integration or repeat check within 02.3 unless named separately.

| Case | Status | Evidence or remaining work | Gate |
|---|---|---|---|
| E01 | P | Catalog and model owner, workspace and grant denial. No real upload phases | .2 |
| E02 | D | Metadata and image inspection | .2 |
| E03 | D | Resource budgets | .2 |
| E04 | D | Byte mismatch and corruption | .2 |
| E05 | D | Upload and inspection lease races | .2 |
| E06 | D | Interrupted six-view import | .2/.3 |
| E07 | D | Competing observation links | .3 |
| E08 | P | Synthetic addition approval expiry and wrong revision. No spatial mutation | .3 |
| E09 | D | Authenticated browser switch | .5 |
| E10 | P | Hold precedence and disposal order. External deletion deferred | .4 |
| E11 | P | Bounded synthetic streams. No thumbnail or receipt delivery | .3 |
| E12 | P | Independent image rollback. No full restoration of observations | .4 |
| E13 | P | Stale cutover invalidation. No actual replica transfer | .4 |
| E14 | P | Parent ownership, immutable DAG and missing parent. Scientific review deferred | .5/science |
| E15 | P | Catalog DEBUG and sanitized model denial. Provider telemetry deferred | .5 |
| E16 | P | Existing observation diagnostics and symbolic witness loss. No integrated commit | .3 |
| E17 | D | Private inference disabled | .5/future |
| E18 | P | Empty, populated and legacy upgrades plus baseline journal suite. No importer | .5 |
| E19 | D | Multipart disabled | .5/future |
| E20 | P | Authority outage, resolution proof and approval invalidation. No external journal | .4 |
| E21 | M | Marker blocks old ticket, prior streams finish | .3 |
| E22 | M | Repeated cancellation preserves newer withdrawal | .3 |
| E23 | P | Stale grant or session context rejects promotion. No uploader | .2 |
| E24 | P | Grant rotation and foreign workspace denial. No maintenance job | .2 |
| E25 | D | Identical media equality and side channels | .2 |
| E26 | P | Fresh post-removal fixture approval only | .3 |
| E27 | M | Early hold blocks claim, late hold records incident | .4 |
| E28 | P | Old primary blocks retry until witness matches. Missing-byte repair deferred | .4 |
| E29 | P | Old ticket and grant invalidation. Actual queued workers deferred | .4 |
| E30 | P | Stale delete after cutover and rollback rejected. Physical delete fencing deferred | .4 |
| E31 | D | Aggregate decoder and scratch budgets | .2 |
| E32 | D | Authenticated browser history and previews | .5 |
| E33 | P | Multi-parent suppression. No ledger integration | .3 |
| E34 | M | Opaque transformation preserved, calibration erased and old image blocked | .4 |
| E35 | D | Actual association replay comparison | .3 |
| E36 | M | Outage invalidates prior approvals, latest vector required | .4 |
| E37 | M | Recovery supersedes paused cutover | .4 |
| E38 | M | Marker invalidates both release approvals | .4 |
| E39 | M | Single stale fields and forged refreshed ticket rejected | .4 |
| E40 | P | Post-removal fresh terms, unrelated change and expiry barriers | .3 |
| E41 | M | Joint rollback including witness denied by surviving anchor | .4 |
| E42 | P | Lost claim reply reconciled from committed state, late hold blocks disposal | .4 |
| E43 | M | Lost registry and primary replies, one symbolic generation | .3 |
| E44 | M | Two outstanding unit chunks, no further admission after marker | .3 |
| E45 | M | Aborted marker, competing withdrawal, fresh sign-offs | .4 |
| E46 | M | Claim replay, late hold, replica isolation across M and R | .4 |
| E47 | M | Complete attempt checkpoints, authorization and loss barriers | .2/.3 |
| E48 | M | Shared scoped reservation, intent conflict and receipt lookup | .3 |
| E49 | M | Typed version binding and foreign scope denial | .2 |
| E50 | M | Canonical marker, typed ancestry and fresh chunk controls | .3 |
| E51 | M | All disposal stages, pending ancestors, competing claim and hold, obsolete map | .4 |
| E52 | M | Strict terms, invalid admission and valid retry, authorized receipt lookup | .3 |

## Corrected coverage

Current [02.3.1.2 review candidate](SPRINT-02-3-1-2-REMEDIATION.md) covers 19 model, 20 partial and 13 deferred cases. See [02.3.1.1](SPRINT-02-3-1-1-REMEDIATION.md). E40 remains partial pending association and removal verification. E42 remains partial pending independent competing hold and claim recovery across storage systems.

## Historical Windows verification at 14de022

- Originally reported 13 model cases, 18 partial cases and 13 deferred before independent reclassification. These counts are independent of unittest method counts.
- Before migration, 159 Python tests passed on 0005. Final discovery with TERRA_RUN_DB_TESTS=1 and ResourceWarning always enabled passed 186/186 including 27 new tests and 5 LivePostGIS tests. Zero ResourceWarnings. Alembic check clean after discovery.
- PostgreSQL 16 / PostGIS 3.4 disposable loopback container. Upgraded empty and populated paths to head twice each and ran alembic check. All 1,532 existing synthetic application rows plus 8,500 spatial reference rows matched in the populated comparison. Empty path retained 8,500 reference rows. A separate 0005 database retained all four linked legacy observation, evidence, review and award records after two upgrades and a clean drift check.
- JavaScript 94/94 serial, Chromium 23/23 scripts sequentially without retries including 28/28 integrity cases. Existing Playwright via NODE_PATH, isolated loopback Flask server. Frontend checks ran during backend development. No frontend or Flask changes.
- No hosted CI. LOW-01 remains open. All inherited production gates remain mandatory, including recovery drills, provider, governance and identity reviews. The 90-day terminal receipt window remains provisional. No real bytes, provider installation, authentication activation, public endpoints, inference or blockchain work.

Stop for independent corrective review.
