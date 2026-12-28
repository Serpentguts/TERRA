# Sprint 02.3.0.1 | Private evidence and provenance

Corrective review draft, parent 53590f07c9dcc4b883826b18f5e15419ea19894c. Foundation v0.2.0-observations.1 at 1d5e20aec80cd434efe5bbbbfdde81522972fe30.
This supplements the [amended architecture](SPRINT-02-0-ARCHITECTURE.md).
Read the [lifecycle and API](SPRINT-02-3-0-CONTRACTS.md), [threat model and acceptance tests](SPRINT-02-3-0-THREAT-MODEL.md)
and [approval gates](SPRINT-02-3-0-ROADMAP.md) together. All new capabilities are proposals. No route, schema, provider or permission is enabled.

## What the baseline can prove

| Baseline path and lines | Observation | Design consequence |
|---|---|---|
| photos.js 41-110, field.js 188, 509-622, app.js 523-682 | Canvas produces JPEG copies. Local journal, IndexedDB bytes and draft cleanup can succeed separately. Approval rechecks source and receipt after staging. | Preserve local recovery even when a remote write succeeds. JSON export cannot stand in for media. |
| terra_foundation/identity.py 280 onward and [identity hardening](SPRINT-02-1-3-CREDENTIAL-IDENTITY.md) | Sessions and scoped authority can change while a request waits. Credential bindings can change without changing the principal. | Bind ownership to the permanent principal and workspace. Reauthorize each phase. A device, issuer, filename or storage key proves no ownership. |
| terra_foundation/observation_store.py 246-329 | Replay compares current facts under authorization. The service requires private logging. Its replay equality has no ordered evidence comparison. | Extend the command and replay checks together before accepting evidence. A receipt alone cannot authorize bytes. |
| terra_foundation/schema.py 28-35, services.py 19 onward | A legacy kind and reference can describe evidence without proving custody. Account records have a separate service boundary. | Preserve legacy references as unverified. Never promote them through URL fetching, owner guessing or a legacy review shortcut. |
| terra_foundation/science_inputs.py 8-46 | Typed references describe sources, units and methods. Resolution is a protocol. | Resolve pinned versions under current policy. No inference, award or scientific decision follows from storage success. |

## Proposed boundaries

Account-free journal -> explicit owner selection and preview -> authenticated Flask service -> PostgreSQL authority.
A private storage adapter holds immutable bytes. Isolated inspection workers read quarantine and create separate candidate outputs.
A delivery service reads only authorized verified projections. An independent restriction log survives loss of the primary database.
PostGIS remains the observation geometry authority. No spatial index over media metadata. No provider SDK in domain types.

| Record | Required invariant |
|---|---|
| Asset | Permanent random ID, immutable workspace and principal, kind, state and monotonically increasing evidence revision E. Composite ownership foreign keys on reservations and associations. No transfer. Local policy epoch P is a projection of the independent restriction authority. |
| Generation G | Immutable logical byte version, immutable custody class, private measured length, detected format, server digest algorithm and digest. Keep inspection and verification events separate. A restricted replica map binds G to random key and exact provider version at map epoch M. Never expose digests as lookup IDs. |
| Revision | Append asset ID, E, previous E, G reference, event type, actor reference, server time, reason code and policy version. No historical content snapshots. Keep sensitive manifests separately erasable. Retraction is terminal for this asset. |
| Association | Immutable ordered membership for observation revision O, pinned evidence version and G. Unique asset per live link, unique position per O. Preserve old membership privately for lineage only. Current head and deny fences govern every historical lookup. |
| Derivation | New generation or separate child asset, immutable input versions, process and software version, approved parameters reference, operator category, processing time and verification report. Reject cycles, missing parents and cross-owner edges. Compute access as the intersection of all source permissions. |
| Operational state | Separate limits, reservation, fenced attempt, part inventory, operation receipt, job, retention hold and deletion intent. No media in queues, receipts, audit or restriction history. |

A material change to linked bytes requires a new asset and explicit replacement. Metadata correction appends E and revises the linked O atomically. Link changes advance O and record the resulting pinned versions. The independent authority advances P on policy changes even if bytes are unchanged. Integrity loss immediately blocks dependent use. Changing inputs closes affected assignments and invalidates eligibility without rewriting past decisions. Keep assignment A and scientific decision S independent of O and E.

## Authority boundaries approved for design

Use provider-independent synthetic adapters only. PostgreSQL owns business revisions and active links. A separately durable control service owns the ordered restriction log, operation registry, recovery epoch R and replica-map epoch M. Model independent outages of each facility. Storage owns immutable versions, never grants application access. The [contracts](SPRINT-02-3-0-CONTRACTS.md) define the final release gate. A local cache, valid digest or queued job cannot authorize a read. Require zero acknowledged restriction loss, isolated restoration and independent reconciliation with dual release approval.

Never deduplicate across accounts or workspaces, even for identical bytes, previews, quarantine, caches or derived products. Use separate random keys, isolated cache namespaces, full per-scope accounting and uniform response classes. Reject adapters whose internal sharing exposes equality through quota, timing, errors or references. Preserve local originals and require explicit synchronization. Blockchain and inference remain disabled.

## Custody and privacy

Start with private sanitized stills and synthetic fixtures. Treat the submitted file as untrusted even after local filtering. Strip metadata locally before transmission, explain visible people, text and landmarks, preview the exact selection and require confirmation. Reject unknown formats and suspect location-bearing metadata at inspection. Keep transient input in isolated, non-backed-up quarantine with bounded lifetime. Never copy EXIF, embedded thumbnails, filenames, device IDs, exact capture times or raw parser diagnostics into normal records. Generate outputs afresh from decoded pixels and inspect again. Store minimal dimensions and kind only where needed. Hidden and approximate observations confer no permission for embedded geography. Exact point consent under the [existing contract](SPRINT-02-0-CONTRACTS.md) must include the ordered input versions in its transaction terms. It never permits retaining coordinates in files.

Freeze custody classification at generation creation. Use claimed original, verified acquisition under a separately approved protocol, derivative with known parent, derivative with unavailable parent, or derived scientific product. Only sanitized photographic derivatives enter initial custody. A later authenticity assessment adds a versioned assertion without relabeling bytes. A checksum proves byte continuity only. Leave original instrument files and photographs unchanged at source. Warn when only a browser copy survives. Never substitute a normalized image, thumbnail or model output for an original.

For each transformation preserve restricted opaque parent and output generation IDs, method and software versions, approved parameter reference, operator category, calibration and uncertainty status, permitted time precision and a completeness flag. Record client-side processing as claimed unless verified. Preserve an opaque input stub after quarantine disposal. Separate erasable details from the minimum lineage. After erasure append an unavailable or disposed event and mark reproduction incomplete. If even a reference must be erased, sever its mapping under governance and retain only permitted non-identifying history. Never infer missing calibration or restore erased terms.

An integrity or authenticity failure suspends affected eligibility immediately. Record the reason and affected scope separately from immutable human decisions and historical ledger entries. Reassessment needs fresh independent authority. Only a separately authorized policy process may append a unique compensating ledger entry after review. Restoration or reinspection never automatically awards or reinstates credit.

Future original custody requires a separate opt-in vault, restricted metadata schema, purpose, retention and jurisdiction approval, authorized original readers, independent recovery controls and a reviewed policy for embedded coordinates and sensitive taxa. Preserve authorized bitstreams losslessly, including calibration sidecars as separately governed members. Deny ingest if mandatory redaction conflicts with lossless custody. Withdrawal suppresses originals and descendants immediately. Retain inaccessible bytes only per approved hold schedule and record disposal without claiming continued reproducibility.

## Portable storage and science ports

The storage port takes opaque scoped handles. Require create-if-absent, bounded streaming, exact-version stat/read, conditional deletion, upload abort, inventory reconciliation and verifiable absence. Normalize outcomes to confirmed, absent, conflict, transient or unknown. Listing is a discovery hint only. Reject adapters unable to enforce isolation, immutable reads or generation-safe deletion. Prefer service-mediated transfers for revocation control despite bandwidth cost. No reusable object URLs or cross-owner deduplication.

For relocation use the fenced cutover in [contracts](SPRINT-02-3-0-CONTRACTS.md). Pin a restricted versioned inventory of logical IDs, lengths, digests, lineage, associations, holds and policy epochs. Reverify every immutable generation on the receiving side. Provider versions and ETags never define scientific identity.

Extend ObservationInputs through a versioned manifest resolver. VersionedRef identifies an immutable manifest revision resolving to exact generations. Require schema ID and major/minor version, source revisions, claim origin, acquisition method, sampling event, protocol, typed spatial support, uncertainty status and ordered inputs. Resolve measurements through MeasurementRef with unit definition, calibration reference, detection limits and uncertainty model or explicit unknown. Keep sensitive acquisition details behind separate authorization. Unknown major versions or unsupported required fields block interpretation. Preserve the source and record conversions as new versions.

| Future profile | Preserve | Derived examples |
|---|---|---|
| Micro | Microscopy stack, optical scale, specimen chain, laboratory assay, controls, instrument calibration and batch | Focus composite, segmentation, normalized concentration |
| Field | Photograph sequence, sampling effort, sensor stream chunks, clock uncertainty, geological sample, depth interval and stratigraphic context | Crop, corrected series, interpreted lithology |
| Macro | Drone flight and satellite scene versions, band definitions, acquisition interval, footprint, resolution, coordinate reference and rights | Orthomosaic, resampling, classification raster, zonal estimate |

Large collections need a versioned ordered chunk manifest, completeness checks and separate budgets before admission. Resolve plot, site and landscape membership at the claimed time with explicit overlapping units. Each scale requires its own method, scope and decision. No automatic extrapolation or double counting across overlapping inputs.

Private inference remains off. Prefer offline processing for locality when device isolation and resources permit. A future independently reviewed port accepts a purpose-limited derivative reference, policy epoch, named model version, expiry and output schema. Require informed destination-specific opt-in, isolation, bounded processing, approved region, no training or retention, deletion evidence and egress review. Recheck every parent at dispatch and result commit. Discard late results after restriction. Label suggestions with input lineage, model, uncertainty and limitations. No authority to change facts, grant scientific validity, issue rewards or publish. No fallback to an external provider.
