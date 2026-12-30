# Evidence foundation | Closure review and Field Alpha boundaries

Planning at [v0.2.0-evidence.5](https://github.com/Serpentguts/TERRA/tree/v0.2.0-evidence.5), commit `2fe968c834956eaa437cc1b9b46df5b5f7a3d3f5`. No release authorization. Read the [product plan](SPRINT-02-3-5-FIELD-ALPHA.md) and [pilot protocol](SPRINT-02-3-5-PILOT.md) together.

**Decision requested.** Approve building the phone workflow with generated fixtures first. Keep the evidence foundation open. A participant trial requires its own safety review and explicit release. A trial with server custody requires materially more evidence than a private notebook.

## What is established

| Boundary | Reusable foundation | Missing proof |
|---|---|---|
| Identity and transactions | `identity.py`, `account-context.mjs`, `observation_store.py`, migrations 0001?0005. Permanent principals, verified binding contracts, revocation ordering, revisions, scoped receipts and withdrawal | Synthetic authentication only. Browser journals have no inferred server owner. Real provider recovery, account isolation, supported driver failure behavior and public API review remain open. |
| Evidence catalog | `custody_catalog.py`, 0006, `associations.py`, 0007. PostgreSQL ownership relationships, ordered associations and revision transactions | Service guards check eligibility, consent, current policy and replay. A SQL commit cannot guarantee independent marker durability or safe storage effects. |
| Acquisition | `custody_model.py`, `acquisition.py`, `processing.py`. Immutable work, scoped budgets, reservations, inspection and lineage | Generated SIM1 objects only. No hostile file isolation, OS metering, proof of metadata removal or provider custody. Local JPEG re-encoding is separate. |
| A/A.1 and B/B.1 | `recovery.py`, `disposal.py`. Witnessed outcomes, preservation, holds, per-copy charges and proof before credit | No physical erasure guarantee. Never infer absence from timeout or unlink. Deleting one copy cannot certify disposal of live replicas or backups. |
| C/C.1 | `continuity.py`. Sealed cohort, derivative-only relocation, interrupted sender settlement, exact repair and operation checkpoints | One serialized supervisor with surviving witnesses. No general live migration or loss of all authorities. Quarantine stays local and charged. No implication that B and C are one operational service. |

**Register.** The [60 specifications](SPRINT-02-3-0-THREAT-MODEL.md) retain their original outcomes. The [current classification by ID](SPRINT-02-3-4-C-CONTINUITY.md) supersedes historical summaries. E55/E57 stay model-level. Independent C.1 evidence returns E43 and E47 to model-level following MEDIUM-01. E58 covers witnessed simulated streams. Total **25 model-level, 31 partial, 4 deferred**. Model-level is never a real-media release certificate. No promotion for writing this plan.

## Work still owed

1. **02.3.4 D remains mandatory.** Follow [the restore contract](SPRINT-02-3-4-PLANNING.md). In isolation allocate a fresh recovery epoch before loading mixed-age snapshots. Fence writers, grants, old map publication, jobs, prompts and senders. Lose the primary and outbox. Reconcile each key against independently surviving histories. Exercise missing, older and contradictory witnesses and both orderings of later restrictions, holds, credits and relocation. Repeat replay twice. Assert identical catalog, lineage, charges and audit outcomes, no duplicate credit, no old permission and no canary delivery. E59 needs joint inventory, repair and disposal-credit evidence. E60 needs a complete restore with racing tails, partition and fresh dual release. Only matching privacy and operations approvals over the same unchanged vector permit release. A missing tail keeps isolation. Measure loss and recovery time against approved targets before real custody.
2. **02.3.5 implementation remains separate from this plan.** Complete the [original integration gate](SPRINT-02-3-0-ROADMAP.md). Trace E01?E44 and subsequent corrections through one synthetic journey from capture through withdrawal, restore and compatibility tests. Include E40 staged removal then fresh approval, E42 interrupted disposal and E48 historical replay after restriction. Exercise E09/E32 account switching X to Y to X with delayed success, error, history restore and offline logout. Require zero stale view commits, private caches, resumptions or automatic sends. Test denial of inference and multipart assembly now. E17/E19 full tests precede those separately authorized capabilities. Require independent corrective review of D and integration. Keep E13 and every other partial case open until its exact outcome is demonstrated.
3. **For private notebook evaluation**, shared-device protections, offline reliability, media limits, consent, isolation and local recovery are immediate blockers. A field session draft surviving an offline tab does not prove a cold offline launch. Run the [pilot gates](SPRINT-02-3-5-PILOT.md) before any real use. D and full synthetic integration may proceed separately from fixture UX work. Obtain explicit scope approval before any private-device exception to sequencing. If the distribution path accepts evidence, serves journal data or constitutes production exposure, all applicable production gates apply first. Invitation count never waives a control.

## Route and data inventory

Observed in [server.py](../server.py) and the client entry points. No new routes proposed. These are intended boundaries for a future pilot build, not changes to this repository.

| Current surface | Behavior | Pilot disposition |
|---|---|---|
| GET / and /&lt;path:path&gt; | HTML and allowlisted assets, path and symlink checks | Separate reviewed origin or controlled local package. Only static application files. No development server exposure. |
| GET /api/health and /api/agent/status | Health and agent capabilities | No runtime dependency, no status polling. |
| POST /api/identify and GET /api/species | Image identification and name lookup via agent_api.py | Unavailable to pilot client and host. Typed tentative label or unknown. No credentials. |
| GET /api/weather and /api/nearby | Coordinate-bearing lookups via weather_api.py and inat_api.py | No permission request, query or automatic refresh. |
| POST /api/inat/observations | Configuration-gated publication, accepts token and media when enabled | Keep off. Exclude token UI, preview dispatch, resumed publication and credential reads. |
| Direct browser traffic | basemap.js external tile choices, links and background agent work | Bundled local context only. Enforce at runtime and distribution boundary, including reconnect and deep links. |
| Internal foundation | Flask entry point exposes no observation database, evidence or foundation identity endpoint | Preserve this separation. No live migration, database write API or automatic attachment. |

Journal records use `terra.observations.v1` in localStorage. `field.js` uses IndexedDB `terra-field` for sessions and drafts, including asynchronous work and revision checks. `photos.js` uses `terra-photos` for viewing copies and thumbnails, up to six views. These stores do not share one atomic commit. Preserve current conflict checks and recovery receipts. Test interruption between photo, record and draft cleanup. Never silently replace a damaged entry. `app.js` JSON can contain precise locations, notes and trash history and excludes photos. Spreadsheet and JSON exports are neither safe sharing nor complete backups. Use a fresh isolated profile with no import, automatic reading of legacy data or destructive upgrade. Keep existing version-one readers and export tests green in the ordinary app.

## Inherited controls

Keep the [architecture](SPRINT-02-3-0-ARCHITECTURE.md), [lifecycle](SPRINT-02-3-0-CONTRACTS.md), [identity and observation requirements](SPRINT-02-0-CONTRACTS.md) and all six [production gates](SPRINT-02-3-0-ROADMAP.md) binding. Preserve independent non-rollback restriction history, key reservation, tombstones, permission rechecks, bounded retries, sanitized diagnostics, operator separation, retention precedence and recovery before intake. If all authoritative histories are destroyed there is no unconditional zero-loss claim. Previously released data cannot be recalled.

LOW-01 remains open. Keep the supported filtered engine with hidden parameters and echo disabled. Review logger changes, external instrumentation and redaction separately. Keep provisional fixed-window [processing limits](SPRINT-02-3-2-2-PROCESSING.md), including burst risk at window boundaries, [bounded replacement](SPRINT-02-3-3-ASSOCIATIONS.md) with six active views and at most one archived pair per scoped allowance, and provisional 90-day terminal receipts. None authorizes automatic deletion or determines survey retention. No original vaults, cross-owner deduplication, private inference, financial mechanics or blockchain.
