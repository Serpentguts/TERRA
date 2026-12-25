# Sprint 02.0 | Threat model and security gate

Read with the [architecture](SPRINT-02-0-ARCHITECTURE.md) and [acceptance plan](SPRINT-02-0-CONTRACTS.md). All controls below are requirements for proposed features. This document does not attest to production security.

## Scope and trust boundaries

Protect exact and inferred locations, sensitive taxa, people visible in media, field notes, drafts, identity links, privileged credentials, scientific decisions, XP history and availability. A local observer, a compromised account, a curious authorized reviewer, a malicious uploader, an abusive client, a compromised integration or an operator can each cause harm. Treat browser storage, device clocks, caller-supplied IDs, filenames, image metadata, imports, AI outputs and upstream responses as untrusted.

| Crossing | Allowed flow | Control owner |
|---|---|---|
| Local storage to account | Explicit reviewed selection only | Frontend and import service |
| Browser or future app to Flask | Authenticated and bounded commands | Identity and API maintainers |
| Provider to callback | Login result for the initiating session | Identity maintainer |
| Flask to PostgreSQL | Scoped reads and atomic commands | Domain and database maintainers |
| Upload to quarantine to protected media | Inspected derivatives under a private key | Media worker maintainer |
| Observation to reviewer to reward | Minimized projection, decision, policy event | Science and ledger owners |
| Service to external provider or export | Purpose-specific consent per destination | Integration owner |
| Database to backups, logs and operators | Minimized operational data with restricted access | Operations owner |

High means plausible disclosure, irreversible loss, unauthorized access or invalid science. Medium means bounded operational or accounting impact. These are prospective risks, not confirmed exploits. Unmet high controls block the affected pilot. Medium risks require a recorded owner, containment and a review date. No risk acceptance is implied by this plan.

## Abuse cases and required evidence

| ID / risk | Failure and consequence | Required prevention and detection | Acceptance evidence |
|---|---|---|---|
| T01 High | Account confusion or stale session binds a shared journal to the wrong person | Never infer identity from browser data. Bind login to initiating session, rotate session ID, revoke on logout, reauth for linking. Audit account switches without PII. | Mismatched issuer, expired session and reused callback denied. Switching accounts pauses queues and cannot expose prior previews. |
| T02 High | Owner, reviewer or tenant scope supplied by client grants access | Reject privileged fields. Scope every object, asset, receipt, list, batch and negative result. Recheck expiring grants. Alert on repeated denied access. | Two owners and expired reviewer see no foreign rows, bytes, counts, receipt IDs or distinguishing errors. |
| T03 High | Browser submits unintended writes or renders untrusted content | Same-origin session, CSRF validation, safe text rendering and restrictive content policy. Sanitize export cells. | Missing or foreign origin and invalid CSRF fail on every cookie mutation. Fixture notes remain inert in DOM, HTML and spreadsheets. |
| T04 High | Replay or race restores exact GPS, duplicates a save or loses notes | Unique operation keys, row locks, revision preconditions and typed privacy change. Record conflict counts. | Parallel same and different creates, stale form, two tabs, lost response and delayed device writes preserve current privacy and one identity. |
| T05 High | Coordinates inferred from EXIF, tile traffic, URLs, export jobs, aggregates or restored snapshots | Local outline by default, opt-in providers, sanitized media, owner projections, no-store, invalidate on restriction. Inspect redacted telemetry. | Synthetic location canary absent from unapproved requests, logs, media metadata, exports and restored views. Sparse aggregate publication remains disabled. |
| T06 High | Untrusted or oversized media consumes resources, links foreign files or substitutes evidence | Quarantine, isolated decoding without network access, budgets, immutable generations, owner binding, integrity checks. Monitor rejected uploads and storage pressure. | Invalid content, oversized dimensions, changed generation, foreign asset and unavailable inspection yield no published file, link or award. |
| T07 High | Interrupted upload, journal write or cleanup destroys sole evidence | Durable receipt, idempotent finalization, recheck references, delay cleanup, keep originals and local records. Monitor aging unlinked assets. | Interrupt before and after every commit, retry concurrently, restore backups and compare counts and evidence continuity. |
| T08 High | Self-review, expired credentials or stale evidence creates false verification | Enforce scoped independent review, immutable rationale history, assignment and input version checks. Audit grants and decisions. | Owner-as-reviewer, revoked reviewer, missing evidence, concurrent privacy change and obsolete revision cannot authorize verification. |
| T09 Medium | Duplicate delivery or retraction leaves spendable XP | No financial use. Unique policy grant, current-eligibility read and append-only adjustments. Reconcile ledger totals. | Four concurrent workers grant once. Replayed invalidation adjusts once. Reinstatement off. Science unaffected by ledger outage. |
| T10 High | Public proxy spends credentials or leaks tokens, coordinates or photos | Keep external features off or loopback only until authenticated, consented and bounded. Allowlist hosts and protocols, reject arbitrary fetch targets and unexpected redirects. | Disabled routes make no upstream call. Rate limits, upstream timeout and ambiguous creation response cannot cause automatic republication. |
| T11 High | Misconfigured assets, debugging or telemetry exposes secrets | Keep explicit asset allowlist. Separate runtime and migration roles. Disable debug. Redact before collection. Audit exceptional access. | Test metadata, configs, source files and unlisted paths are unavailable. Synthetic secrets never appear in errors, logs or traces. |
| T12 High | Migration or restore overwrites legacy owners or re-exposes withdrawn data | Expand first, never guess identity. Reconcile counts, hold unmatched rows, restore in isolation, replay restrictions before reopening. | Extension objects survive. Application drift detected. Ambiguous ownership stays inaccessible. Restored withdrawn locations cannot be read. |
| T13 Medium | Unbounded queries or jobs exhaust shared resources | Per-account and per-origin budgets, bounded pagination, statement timeouts, queue limits and emergency kill switches. | Enforce 413/429 responses, bounded retries and backpressure. Failures preserve local capture and independent privacy restriction capacity. |

## Required security profile

**Identity.** Follow [OAuth security best current practice](https://www.rfc-editor.org/rfc/rfc9700.html) for provider integration. No credentials in URLs or browser localStorage. Use a separate host-only session cookie and server-side revocation as described in the [OWASP session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). Restrict allowed hosts and trust only configured reverse proxies. Require HTTPS for account mode. Never enable account sessions on the demonstration HTTP origin.

**Browser.** Default CORS off. Require a session-bound synchronizer token and exact Origin on unsafe browser requests, including upload and logout. Keep GET free of domain mutations. Login callback uses its own single-use state. See [OWASP CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html). Test a same-origin content security policy against existing scripts, maps and image previews before enforcement. Explicitly restrict framing, base URLs, connections and form targets. Disable content sniffing and use no-referrer for private views. Never add blanket third-party or inline-script exceptions. Keep provider tokens outside future journal backups.

**Server.** Apply [per-request authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) in services as well as routes. Parameterize SQLAlchemy statements. Allowlist model fields, media types and sort keys. Bound account actions, bytes, DB time and outbound calls. The existing 34 MiB global Flask cap is insufficient as a per-endpoint policy. Enforce streaming limits at ingress and service. Use [OWASP upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) for layered validation. No public storage bucket or inline rendering of uploaded active content.

**Operations.** Isolate migration credentials from application and worker roles. Require managed transport and storage protection, including backups. Keep secrets in approved runtime configuration outside the served tree. No new cryptographic dependency. Review dependency versions, maintain a reproducible build and rerun negative fixtures for changes. Never use real journal data in CI.

## Detection, containment and release decision

- Record request ID, coarse event time, internal actor and resource IDs where necessary, action, scope, revision, result and reason code. Limit access to the audit stream. No raw body, email, coordinates, media key, upstream token, cookie, note, URL query or full provider response. Pseudonymous IDs are sensitive too.
- Track denied access, account switches, stale revisions, failed scans, queue lag, media inconsistencies and unexpected awards. Establish thresholds and retention with operations before a pilot. Require an audit record in the same transaction for successful sensitive changes.
- On suspected disclosure, stop outbound jobs and private delivery, revoke sessions and grants, preserve restricted audit evidence, assess affected observations and notify the responsible privacy lead. On corruption, freeze affected writes and XP, reconcile receipts and restore to an isolated copy. Reapply restrictions before reopening. Keep browser-local work available. Never auto-upload after recovery.
- Open decisions for sign-off include provider and recovery policy, shared-device UX, permitted regions and retention, protected taxa rules, reviewer qualification authority, independent review capacity, availability and restore objectives, incident contacts and notification duties. Validate with the relevant data stewards. Existing copies already shared, compromised endpoints and location clues in visible scenes remain residual risks.
