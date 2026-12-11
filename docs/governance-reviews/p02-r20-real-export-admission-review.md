**APPROVE — one bounded research-only R20 export attempt, conditional on a fresh exact one-use Coordinator grant and the existing fixed protected-key path.**

Reviewed dirty HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. Approval binds the working-tree hashes below, not HEAD alone.

**EV-001.R19.1: CLOSED.** The R19→R20 delta gates output deletion on successful diagnostic persistence. Actual `orchestrate()` fault tests exercise both diagnostic persistence failure and simultaneous diagnostic/final-receipt persistence failure. Both retain the protected output and original `worker-failure.json`, remove verified containers/control, and explicitly report retention. Normal successful diagnostic persistence retains the previous cleanup behavior.

Worker R6, export algorithm R5, R19 controller/tests, and inherited R18 artifacts match their preserved pins. The 512-byte closed diagnostic schema, allowlisted codes, SQLSTATE-class reduction and inherited isolation guards remain unchanged.

Fresh independent checks:

- **PASS:** inline Python source/snapshot hash verification and in-memory compilation — exit **0**; **29 source pins, six snapshot pins match**, 11 runtime artifacts readable.
- **PASS:** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_export_worker_r6_diagnostics scripts.tests.test_p02_r8_r20_real_export_controller -v` — exit **0**, 44 run, **43 passed**, one Windows symlink privilege skip; 10.465 seconds.
- **PASS:** `D:/Miniconda3/python.exe -B scripts/p02_r8_research_export_controller_r20.py --preflight-only` — exit **0**, Docker/database/runtime authorization false.
- **PASS:** `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` — exit **0**, 47 requirements.

Exact admission pins:

```text
R20 controller:
55936a1022f9b5a1632f9f0c0e15520a98a41083fdd0fc6f1ea0969cffe4ba14
R20 tests:
542c57424f434dfc5aec56986e9a142ac5f6cf4746a57a96b69f6000084c790f
Worker R6:
4d7e9ad6eb1d944b4adf5d7f2b932f9f7721e69c7282a160e6192712b4192965
Export algorithm R5:
d6920dc30c9894d9875905c5b502b146ba2cd4a2a86e4b512fa3ba97f8dcfca3
Contract:
bf599622a2480b17735d953b5fc87e80d8ad144098e9299e378dd6911908e7f9
R20 verification packet:
e28f8c84915a9a3ef7b6940ca72206abe5f0ec7bf50f3036e7fbafdd7e615921
PostgreSQL image:
sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24
Worker image:
sha256:184d2290ea0cec6fcd7bfc27a54643dd9b8010646dc04e13ea6137d9088f44a5
```

The new grant must bind the **complete exact 11-entry** `runtime_artifact_pins(load_contract())` map: controller R20, worker R6, algorithm R5, both SQL projections, `pg_hba.conf`, `create_reader.sql`, `10-create-reader.sh`, audit helper, profile and TOC. It must also bind contract/input/resources, owner scope/policy, this saved review’s path/hash, fresh token, valid timestamps and Coordinator/reviewer provenance. Previous grants must not be reused.

Approved command template:

```powershell
D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r20 --run --grant '<fresh exact R20 grant>' --key-file '<existing fixed protected-key path verbatim>' --owner-policy-approved
```

Prospective receipts, bounded diagnostics and consumed-grant marker belong under `docs/evidence/p02/r8-export/runtime-package/r20-bounded-inspect-projection/run-state-r20`.

**NOT RUN / UNVERIFIED:** actual Docker execution, restore/export success and underlying R18 failure cause. No Docker, network, DB, key contents, dump body, real-data processing or permanent edits performed. No training, upload, serving or product acceptance approved.

Delivered to Coordinator. No migration reviewer currently exists for direct routing.
