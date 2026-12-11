**VERDICT: APPROVE** one bounded, research-only R15 real export attempt with a fresh, exact, one-use Coordinator grant and the existing fixed protected-key path.

```powershell
D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r15 --run --grant '<fresh exact R15 grant>' --key-file '<existing fixed protected-key path verbatim>' --owner-policy-approved
```

The grant must pin this verbatim review’s path and SHA-256, include Coordinator and independent reviewer provenance, and use a fresh token and UTC validity window. Use the exact input, image IDs, network mode, resource caps, owner policy and scope expected by `_check_grant`. The limits are 6,000 seconds and 250,000 candidate pairs. A failed attempt consumes the grant.

- **Contract** `bf599622a2480b17735d953b5fc87e80d8ad144098e9299e378dd6911908e7f9`
- **Controller** `scripts/p02_r8_research_export_controller_r15.py` at `db73afc70067b64b125e077dbd525a26e27696dc6a9d12e3a16a3e51c335d144`
- **All 11 runtime artifact pins** match the R13 manifest’s `runtime_artifact_pins`, with the R13 controller entry replaced by the R15 path and digest above. The R13 manifest SHA-256 is `abf7a662def09e98c714e0073b08e62b512afd365215e46ed10531a7d97d4c4b`. [R13 manifest](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r13-real-export-admission-corrections/source-pins-r13.json)
- **Owner policy** `223d73b3204d934bbf785cfb5f2b227bebb86044e9b8ab3152fc15f63d14f6eb`
- **Owner scope** `docs/decisions/2026-11-04-p02-execution.md` at `1c7450bf9d55d3ce4ef0e72d712886ca4c7b91368cb923a1cc69196f1b0260ae`

The R14-to-R15 diff preserves the loopback topology, mount and ACL guards, restore and query logic, cleanup ownership, and the 8,192-byte inspect cap. R15 records an allowlisted phase and category, bounded elapsed time, and numeric return code when available. Runtime and cleanup diagnostics are separate. The added fields carry no raw exception text, stderr, arguments, environment, IDs, or paths. R14 recovery records cleanup of both exact containers and both owned directories. The failed R14 operation and restore outcome remain **UNVERIFIED**. [R15 controller](/D:/project/scrapping-999/scripts/p02_r8_research_export_controller_r15.py) · [R14 recovery review](/D:/project/scrapping-999/docs/governance-reviews/p02-r14-real-export-recovery-review.md)

| Independent check | Observed result |
|---|---|
| `git diff --no-index` on the R14 and R15 controllers | Exit 1 with the expected differences |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r15_real_export_controller -v` | Exit 0, 33 PASS and 1 SKIP |
| `D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r15 --preflight-only` | Exit 0, `READY_FOR_RE-REVIEW`, `runtime_authorized=false` |
| `D:/Miniconda3/python.exe -B -` with pin and in-memory compile assertions | Exit 0, 14/14 input, 4/4 snapshot and 11/11 runtime pins matched, both sources compiled |
| `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` | Exit 0, governance consistency PASS for 47 requirements |

**EV-001, nonblocking.** The writer receipt misidentifies the skipped test. The Windows ACL lifecycle test passed. `test_cleanup_refuses_reparse_content_and_leaves_it_untouched` skipped because Windows denied symlink creation. [Writer receipt](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r15-real-export-controller-diagnostics/verification-r15.json)

HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty working tree with the R15 controller, tests, and packet untracked. Docker, database access, and real export were **NOT RUN** in this review.
