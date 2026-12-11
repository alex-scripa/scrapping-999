**APPROVE** — safe for one bounded R9 fixture run after the Coordinator issues a fresh grant bound to this exact contract SHA. This is isolation approval only; runtime remains **NOT RUN**.

**Reviewer identity:** `/root/p01_r9_safety` — independent read-only reviewer.

**GR-001:** No safety findings blocking the run.

- The contract SHA is `7efbafd152bd00cb36471279362a5843fb4e38bc5f41170d99fc19cc4b6c70f4`. Its 221 pinned files all match. The offline preflight returned `READY_FOR_SAFETY_REVIEW`, zero errors or unavailable items, and `runtime_executed: false`. Contract head matches `git rev-parse HEAD`: `623f3d494d864e529a3f032c93646ecfe3ef37e5`.
- R8→R9 changes the geo scenario pin and adds six supporting pins. The imported JSON matches the preserved `GEO_IMPORT_ROWS_JSON` evidence; its sample SHA matches the pinned OSM sample. The scenario inserts those rows into the token-scoped fixture database, calls `GeoModelFeatureService.rebuild()`, and checks dataset hash and spatial outputs.
- Inherited bounds and isolation remain pinned: three suites; 300-second overall cap; network-none runner; loopback-only PostgreSQL sharing the runner network namespace; PostgreSQL data in tmpfs; no host mounts, published ports, egress, host/research DB, or pull/download; ownership-labeled teardown.
- **Recheck:** `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/p01-integrated-fixture-contract-r9.json --offline` → exit 0, `READY_FOR_SAFETY_REVIEW`. No fixture runtime or product acceptance is claimed.