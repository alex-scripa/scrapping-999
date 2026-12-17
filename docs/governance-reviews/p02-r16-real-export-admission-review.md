**BLOCK — exact R16 real-export admission.**

**EV-001 — FAIL: required environment values are truncated.** In [controller line 52](/D:/project/scrapping-999/scripts/p02_r8_research_export_controller_r16.py:52), the template applies `split . "="` then selects `index $parts 1`. Thus `POSTGRES_USER=p02_bootstrap=UNEXPECTED_SUFFIX` projects as the permitted `p02_bootstrap`. The fixture uses `partition("=")`, preserving the suffix, so it does not reproduce this behavior.

A disposable synthetic reproduction through the production parser and guard exited **0**, printing:

```text
full-value fixture REJECTED R5_ENVIRONMENT_CONTRACT_MISMATCH
split/index1 projection ACCEPTED tampered required value; synthetic split model, not Go execution
```

Required correction: preserve the full value after the first separator, or reject additional separators for these exact required entries, and test the actual template semantics.

Checked at dirty HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`:

- **PASS:** 12 source pins and four snapshot pins match. Controller SHA-256: `7601d41c7f2d34ff441566a1291d7b58f85e13c252316ce44bea6e50a0b6842e`.
- **PASS:** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r16_real_export_controller` — exit **0**, 37 tests, one skip.
- **PASS:** controller `--preflight-only` — exit **0**; `docker_called=false`, `database_access=false`, `runtime_authorized=false`.
- Static comparison found the fields consumed by existing runtime/cleanup guards retained. The 8,192-byte capture cap remains. Missing/duplicate scalar fields and unknown fields reject; role guards reject duplicate/unknown environment names.
- **NOT RUN / UNVERIFIED:** Docker/Go template evaluator and primary implementation semantics. No local Go toolchain/source was found. Optional `.Config.Healthcheck.Test` remains an evaluator uncertainty; historical local evidence already records optional Healthcheck dot-access failure, though current create commands disable healthchecks explicitly.
- R15’s measured 8,260-byte overflow and recovery evidence remain preserved.

No runtime CLI is approved. No Docker, network, database, key, dump body, real data, or permanent writes were used. No `migration_reviewer` agent is currently present; findings delivered to Coordinator.
