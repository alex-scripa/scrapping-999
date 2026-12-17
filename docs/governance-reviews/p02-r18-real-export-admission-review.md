**APPROVE — one bounded research-only R18 export attempt, conditional on a new exact one-use Coordinator grant and the existing fixed protected-key path.**

Reviewed dirty HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. Approval binds these working-tree hashes; HEAD alone does not identify the untracked R18 files.

Fresh independent checks:

- **PASS:** 26 source-input pins and four snapshot pins match; in-memory compilation succeeds. Check command exited **0**.
- **PASS:** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r18_real_export_controller -v` exited **0**: 39 tests run, **38 passed**, one Windows symlink privilege skip.
- **PASS:** `D:/Miniconda3/python.exe -B scripts/p02_r8_research_export_controller_r18.py --preflight-only` exited **0**; `docker_called=false`, `database_access=false`, `runtime_authorized=false`.
- **PASS:** `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` exited **0**; `Governance consistency PASS: 47 requirements`.

R17’s measured environment-name evidence identifies `DOCKER_PG_LLVM_DEPS` for the exact pinned PostgreSQL image. R18 permits it only for PostgreSQL after image-identity validation; worker, arbitrary-name and secret-name rejection remain exercised. The R17→R18 source delta otherwise changes revision paths and clears stale `cleanup_error` when final guarded cleanup failures are empty. Primary runtime failure and genuine cleanup failures remain separate.

R17’s preserved receipt reports successful cleanup steps and empty cleanup-failure lists. Its independent cleanup verification reports both exact IDs and output/control directories absent. This supports correcting future receipt classification; it does **not** turn the failed R17 export into a success.

**EV-001 — nonblocking evidence wording:** the handoff says “39 tests passed; 1 … skip.” The actual result is 39 run, 38 passed, one skipped. The structured verification records the run count correctly.

Exact pins:

```text
R18 controller: afc3e41dfe39e17c86880809b6a0341fabecab59e8c2c3ef754928b0169ffd1d
R18 tests:      6b2b992ffb866bfa97e2a3597d0199f66e8d75ab7eb63c474b741cab8e453e1a
Contract:       bf599622a2480b17735d953b5fc87e80d8ad144098e9299e378dd6911908e7f9
PostgreSQL:     sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24
Worker:         sha256:184d2290ea0cec6fcd7bfc27a54643dd9b8010646dc04e13ea6137d9088f44a5
```

The fresh grant must bind the complete 11-entry `runtime_artifact_pins(load_contract())` map, exact contract/input/resources, and the saved independent review’s hash. Preserve the fixed key path verbatim and use a fresh token; R17’s grant is consumed.

Approved command template:

```powershell
D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r18 --run --grant '<fresh exact R18 grant>' --key-file '<existing fixed protected-key path verbatim>' --owner-policy-approved
```

Actual R18 receipts and grant-consumption markers will be created under `docs/evidence/p02/r8-export/runtime-package/r18-bounded-inspect-projection/run-state-r18`, **not** inside the correction packet directory. That is a prospective runtime path, not missing historical evidence.

**NOT RUN / UNVERIFIED:** Docker/template execution and actual export success. No Docker, database, network, key contents, backup body, real-data processing, or permanent source/document changes were performed. No training, upload, serving, or product acceptance is approved. Verdict delivered to Coordinator for onward review routing.
