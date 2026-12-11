# P-02 exact-snapshot safety checkpoint

Date: 2026-11-04. Checkpoint state: **CANDIDATE REJECTED; NO RUNTIME GRANT REQUESTED FOR THIS ARCHIVE.**

## Exact candidate

- Relative path: `runtime/backups/scrapping999-before-smoke-20261030T085520Z-9d61de19.dump`
- SHA-256: `604a37bafa204045a240c56a6c6f24ca0eeebb86d6848270b9e2ed63e9962143`
- Bytes: `487599137`
- Recorded source: PostgreSQL 17.11 custom-format dump, completed `2026-10-30T08:56:34.9171182Z`, full archive read exit 0, not restored.
- Exact manifest: [input-manifest.json](input-manifest.json)

## Safety finding and decision requested

Saved TOC does not contain V20/V21's `property_listing_version` and experimental dataset objects. It therefore cannot supply the P-02 versioned observations and frozen-dataset contract as currently scoped. The archive may be historical, is not established as sanitized or disposable, and is not suitable for this profiling workflow. No restore/profile command is safe or useful against it. No grant should be issued for this hash.

Coordinator action needed: identify an owner-authorized and privacy-reviewed disposable snapshot/export with the required schema and data provenance, or approve a concrete safe acquisition path. Once its exact hash is known, produce a new input manifest and review the exact profiling contract. Only then request a fresh independent safety review and exact grant for that snapshot/spec pair. This checkpoint is a stop condition, not a request to execute against the rejected archive.

## Proposed future profiling envelope (not executable yet)

Run only against a fresh disposable copy pinned by exact input hash. No working DB credentials, production endpoints, or external HTTP; network disabled. Use a read-only profiling identity and a read-only transaction; never run migrations, application startup, scheduler, or cleanup against the source. Emit aggregate counts only; redact addresses/free text and avoid row-level identifiers. Bound wall time to 15 minutes, memory to 2 GiB, temporary storage to 1 GiB, and CPU to 2 cores. Stop on schema/hash mismatch, unexpected extension/trigger behavior, network requirement, resource ceiling, or any target not uniquely owned by the run. Do not delete source/history. Cleanup may remove only resources carrying this run's unique ownership token after exact identity verification.

Those limits are a proposed cap for review, not permission or evidence that a runtime is safe. Exact commands, image/runtime IDs, mount/network policy, cleanup procedure, and owner token must be filled from the newly identified snapshot and included in the fresh reviewer request. Training is a separate future plan and remains unauthorized.
