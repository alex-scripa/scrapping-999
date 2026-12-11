# P-02 data inventory — offline checkpoint

Date: 2026-11-04. Status: `BLOCKED_NO_SUITABLE_SNAPSHOT`. This inventory covers repository artifacts and schema evidence only. No backup restore, backend/DB runtime, live-source access, profiling, or training was run.

## Candidate archive examined

| Property | Evidence |
|---|---|
| File | `runtime/backups/scrapping999-before-smoke-20261030T085520Z-9d61de19.dump` |
| Size | 487,599,137 bytes |
| SHA-256 | `604a37bafa204045a240c56a6c6f24ca0eeebb86d6848270b9e2ed63e9962143` |
| Archive metadata | PostgreSQL custom format; `pg_dump` 17.11; source container named `scrapping-999-postgres-1`; archive read exit 0 |
| Provenance limits | Metadata calls this an online consistent dump completed 2026-10-30 and says it was not restored. This does not establish that it is current, sanitized, disposable, or suitable for P-02. |
| Required-schema check | The saved archive TOC has no `property_listing_version`, `experimental_dataset`, or `experimental_dataset_row` entries, while repository migrations V20/V21 define those tables. |
| Disposition | **Reject as P-02 profiling input.** Do not restore or treat migration files as proof they were applied to the source database. |

The corresponding metadata and SHA sidecar agree with a fresh file hash. The archive was not opened beyond metadata and the existing TOC listing. No raw rows or user text were read or printed.

## Six-segment data profile

No eligible frozen dataset was available, so counts, unique physical objects, observation dates/depth, missingness, currencies, price distributions, coordinate quality, review status, duplicate groups, exclusion reasons, and legacy-provenance rates are all **NOT MEASURED** for each segment:

| Property type | Sale | Daily rent | Monthly rent |
|---|---|---|---|
| Apartment | Not measured | Not measured | Not measured |
| House | Not measured | Not measured | Not measured |

Synthetic P-01 fixtures are not population evidence and were not substituted for these measurements. No sanitized dataset was created or hashed. No conclusion about data sufficiency, spatial coverage, label quality, representativeness, or holdout feasibility is supported.

## Source-code inventory (availability is not population evidence)

- Migration V20 defines immutable `property_listing_version` rows and review audit records; V21 defines `experimental_dataset` and membership rows. These migrations are repository sources, not proof of live schema state.
- The P-01 experimental selector reads versioned observations and dated review decisions, restricts six property/offer combinations, requires positive price/area and dated FX, and excludes pending/unresolved/legacy-current rows. Its bounded technical contract does not establish ML eligibility, cross-source deduplication, representativeness, or model quality.
- Version payload/schema candidates include asking price/currency, area, rooms/floors, coordinates, raw address and typed features. Geo model feature sources include OSM-derived fields. Feature quality, as-of availability, privacy suitability, and predictive utility remain unmeasured.
- Existing `ml/` inventory contains the OSM importer and tests; no confirmed P-02 dataset loader, split implementation, trainer, evaluator, model registry, or confidence calibration pipeline was found.

## Required next input and privacy boundary

Coordinator must identify an owner-authorized, disposable, sanitized snapshot whose exact file hash and schema evidence establish V20/V21 objects. Preserve the source history; do not infer migration state from SQL files. Before any restore or DB/backend command, submit that exact input plus the exact profiling contract for fresh independent safety review and obtain Coordinator's exact grant. Do not inspect `.env`, expose credentials, emit raw addresses/text, or connect to a working database or external HTTP service. The archive above is not the requested input.

The eventual frozen sanitized profile dataset must have a manifest and content hash, be derived only from a suitable authorized source, and exclude or redact raw address/free text unless separately approved as necessary. Until then, every segment profile field remains unreported rather than estimated.

## Commands and results

Offline inventory commands used:

```powershell
Get-Item runtime/backups/scrapping999-before-smoke-20261030T085520Z-9d61de19.dump | Select-Object FullName,Length,LastWriteTimeUtc
Get-FileHash runtime/backups/scrapping999-before-smoke-20261030T085520Z-9d61de19.dump -Algorithm SHA256
Get-Content -Raw runtime/backups/scrapping999-before-smoke-20261030T085520Z-9d61de19.dump.metadata.json
Get-Content -Raw runtime/backups/scrapping999-before-smoke-20261030T085520Z-9d61de19.dump.sha256
rg -n "property_listing_version|experimental_dataset|PostgreSQL Database Dump" runtime/backups/scrapping999-before-smoke-20261030T085520Z-9d61de19.dump.toc.txt
```

The file hash matched metadata and sidecar. The TOC query returned no required table-name matches; the only output was the recorded `pg_dump` version line. These were read-only filesystem operations. Runtime profiling budget consumed: 0 CPU-minutes / 0 DB sessions / 0 external requests / 0 training runs. Backup files were not modified.
