SAFETY_VERDICT=APPROVED_FOR_STAGED_EXECUTION

Reviewed HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, with substantial existing tracked/untracked workspace changes; approval binds the frozen content hashes, not HEAD alone.

- Manifest SHA256: `8c801b1eaaddf372a13de45dafb37254b39084eb39a8554fb4738a43560a5d2f`.
- Contract SHA256: `4567bec001be8fa31e171d0ce524850304deebd131a7d9848adbc0d968f43a9d`.
- Independent Python SHA256/JSON/XML inspection: exit 0; 395 hash references checked, no missing files or mismatches; 193 contract inputs.
- Before-snapshot comparison confirms four modified existing paths plus the new restoration helper. No production source changes in this corrective delta.
- Prior package’s 21 handoff/evidence references still match. Goals, requirements, specification, implementation plan and acceptance match the previous run snapshot.

Commands independently executed:

1. `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline` — exit 0; `READY_FOR_SAFETY_REVIEW`, 193 inputs, errors/unavailable empty, runtime false.
2. `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` — exit 0; `Governance consistency PASS: 47 requirements`.
3. Read-only Python hash/XML inspections — exit 0. Saved safety XML contains 15 testcases, zero failures/errors/skips. This is retained writer evidence; Maven was **NOT RUN** independently.

The restoration helper runs immediately after initial HTTPS ingestion and before version mutations. Its three controlled 404 observations call the availability service directly. The exact synthetic queue update requires source, listing identity, canonical URL and COMPLETED status, with exactly one affected row.

Restoration calls the real `DetailProcessingService.process(1)`. Source inspection confirms HTTP→parser→normalizer→validator→BNM→persistence, without a direct persistence bypass on this restoration path. Assertions meaningfully require completed processing, active/reset state, identical version/lineage/payload, retained price facts and prior lifecycle rows, exactly three HTTP404 observations plus DEACTIVATED/REACTIVATED, restored list/map visibility, detail2/BNM2, journal4 and unmatched0. Earlier helper changes only adjust cumulative request/event baselines.

Isolation remains intact in inspected sources: exactly two main tests; network-none runner; PostgreSQL in its owned namespace with loopback and tmpfs; no host mounts/ports/socket; strict HTTPS URI and certificate checks; scheduling processor removal; effective-property and DB identity/empty-schema checks before Flyway; independent cleanup interception; ownership-checked teardown. Existing 300s overall, 120s readiness/context, 30s test-body and 30s teardown boundaries remain.

EV-001-P01-RHTTP-01 — NONBLOCKING reference ERROR: the coordinator task names nonexistent `docs/evidence/p01-restoration-http-2026-10-30/commands.json`. The actual handoff correctly links `checks.json`, which contains commands, exits and artifact references. Use that existing path in the review record.

Allowed next boundary: Coordinator may issue a fresh grant at `docs/governance-reviews/p01-restoration-http-execution-grant.json`, binding the exact contract hash above, this independent review, `verdict=APPROVE` and `runtime_authorized=true`, then execute:

```text
D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/p01-restoration-http-execution-grant.json
```

Runtime outcome and corrected timing remain **NOT RUN / UNVERIFIED**. Scheduler recovery remains outside this proof. Fresh independent result review is required before closing EV-001-P01-AV-01. No acceptance, full P-01 closure or deployment is approved. No files were edited.
