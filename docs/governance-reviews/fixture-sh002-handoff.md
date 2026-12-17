# SH-002 partial report correction

2026-10-30. **READY_FOR_SAFETY_REVIEW / READY_FOR_RE-REVIEW**. Applied only [SH-002](fixture-https-safety-review.md). No Java/HTTPS/DB/transport/isolation/cache changes, no Docker/runtime/listener/TLS generation. Previous reviews/runs/evidence preserved; no grant created.

`execute_with_reports` now runs report sanitization in a nested finally even when `docker cp` writes partial files and then fails/times out. Only a newly-created direct child of the owned run evidence directory is processed, after exact runnerID+label verification. Existing/foreign directories are never processed. Every regular captured file is redacted and verified; on read/write/redaction failure its exact owned entry is unlinked. Nested owned directories are processed without traversing symlinks/reparse points/junctions; link/special/hardlink entries are removed instead of written through. Individual cleanup errors are aggregated so other partial files are still processed. No recursive/shared/outside-target deletion.

Original Maven exception identity/nonzero remains primary. Copy/capture error and redaction error are recorded separately with fixture secret redacted. Capture/redaction failure after successful Maven still fails. Copy command events retain sanitized underlying diagnostics. No partial report bypasses the finally because `cp` raised.

Two new pure negatives simulate partial XML/nested text writes followed by copy exception and assert no raw password remains; simulate redaction write failure and assert exact owned artifact removed while outside file is unchanged. Both preserve original Maven error and capture diagnostics. Existing foreign ownership refusal remains tested. First new-test attempt had one assertion failure because DockerOperationError string intentionally points to sanitized command events instead of embedding stdout; expectation corrected to the actual cp error, with no behavior relaxation.

[Checks](../evidence/fixture-sh002-2026-10-30/checks.json), [before](../evidence/fixture-sh002-2026-10-30/before-snapshot.json), [after](../evidence/fixture-sh002-2026-10-30/after-snapshot.json): Python13tests,0failures/errors/skips; preflight0, adapter2 NOT_RUN, governance0/47. Java unchanged/not rerun; previous14tests remain historical. Only launcher, Python tests and contract are modified existing paths; this handoff/new evidence added. State/testing unchanged. All product/requirements/acceptance/old reports/evidence unchanged. Baseline/EV-001/MGOV-6 remains BLOCKED.

Fresh independent review must close SH-002. Coordinator then binds a grant to checks' new exact contractSHA and actual reviewer identity/report; old grant intentionally mismatches. Same bounded entrypoint only after approval:

```powershell
& D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/fixture-smoke-execution-grant.json
```
