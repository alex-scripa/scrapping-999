**VERDICT: APPROVE** one bounded, research-only R14 real export using a fresh, exact, one-use Coordinator grant and the existing fixed protected-key path.

```powershell
D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r14 --run --grant '<fresh exact R14 grant>' --key-file '<existing fixed protected-key path verbatim>' --owner-policy-approved
```

The grant must pin the verbatim review’s path and SHA-256, record Coordinator and independent reviewer provenance, and use a fresh token and UTC validity window. Use the exact input, image IDs, network mode, resource caps, owner policy and scope fields expected by `_check_grant`. The total runtime cap is 6,000 seconds and the candidate-pair cap is 250,000. A failed attempt consumes the grant.

- **Contract** `bf599622a2480b17735d953b5fc87e80d8ad144098e9299e378dd6911908e7f9`
- **Controller** `scripts/p02_r8_research_export_controller_r14.py` at `b60be303125edab3e5c0dba3d398c605431e4a7c74ac4cb7dc699ad27b2845b3`
- **All 11 `artifact_sha256` entries** are the independently matched `runtime_artifact_pins` from the R13 pin file at SHA-256 `abf7a662def09e98c714e0073b08e62b512afd365215e46ed10531a7d97d4c4b`, with the R13 controller entry replaced by the R14 path and digest above. [R13 pin file](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r13-real-export-admission-corrections/source-pins-r13.json)
- **Owner policy** `223d73b3204d934bbf785cfb5f2b227bebb86044e9b8ab3152fc15f63d14f6eb`
- **Owner scope** `docs/decisions/2026-11-04-p02-execution.md` at `1c7450bf9d55d3ce4ef0e72d712886ca4c7b91368cb923a1cc69196f1b0260ae`

The R13 diagnostic measured a single 64 MiB socket tmpfs at `/run/postgresql`, a failed `/proc/1/ns/net` probe, and a successful `/proc/self/ns/net` probe with loopback-only interfaces and routes. The recovery follow-up records `RECOVERED_AND_CLEANED`. R14 resolves the socket path inside the exact PostgreSQL container, requires one mount at the resolved target within the two reviewed aliases, and retains exact tmpfs size, type, source, and mount flags. It captures the validated self namespace before the first tmpfs check so that cleanup can revalidate it if that check fails. The source diff carries forward exact binds, loopback-only reader SCRAM authentication, container ownership and cleanup guards, and the worker namespace comparison before export authorization. The worker’s PID 1 namespace probe runs in the Python worker context. Its behavior remains unverified on the proposed run, and an absent or different namespace blocks authorization. [R14 controller](/D:/project/scrapping-999/scripts/p02_r8_research_export_controller_r14.py) · [R13 diagnostic](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r13-real-export-admission-corrections/run-state-r13/df7cf907c107ddd47eb42bf6-tmpfs-diagnostic.json) · [R13 recovery follow-up](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r13-real-export-admission-corrections/run-state-r13/df7cf907c107ddd47eb42bf6-recovery-followup.json)

| Independent check | Observed result |
|---|---|
| `git diff --no-index -- scripts/p02_r8_research_export_controller_r13.py scripts/p02_r8_research_export_controller_r14.py` | Exit 1 with the expected source differences. |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r14_real_export_controller -v` | Exit 0. 30 PASS, 1 SKIP due to unavailable Windows symlink creation privilege. |
| `D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r14 --preflight-only` | Exit 0. `READY_FOR_RE-REVIEW`, `runtime_authorized=false`. |
| `D:/Miniconda3/python.exe -B -` with local pin, compile and route assertions | Exit 0. 7/7 source inputs, 4/4 snapshot entries and 11/11 runtime pins matched. Contract and owner hashes matched, both sources compiled in memory, and the preserved R13 route output passed the production parser. Verification receipt SHA-256 `aa100db9b1784b8d9bf3782d1a2a3fe585d0655e931135a4619bab5fd152e400`. |

**EV-001, nonblocking.** The writer receipt labels the skip as the Windows ACL lifecycle check. The independent run passed that check and skipped `test_cleanup_refuses_reparse_content_and_leaves_it_untouched` because Windows denied symlink creation. [Writer receipt](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r14-real-export-controller-correction/verification-r14.json)

`master` HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty tree with the R14 controller, tests and packet untracked. The review applies to the hashes above. Docker, database access, real smoke and export are **NOT RUN**. Live mount resolution, restore, worker connectivity, projection and teardown for R14 are **UNVERIFIED**. No permanent writes were made.
