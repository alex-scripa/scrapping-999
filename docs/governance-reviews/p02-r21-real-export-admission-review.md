**BLOCK — EV-001.R21.1: valid worker diagnostics can exceed the parent persistence limit.**

Reviewed dirty HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, bound to packet working-tree hashes:

- Controller R21: `d69bb5d921bd0440cc06df1670a23d131a90c1daedba2181d67736b2372f2c59`
- Worker R7: `8668a0f3b2067e97c0cdfed65ac13c7af10f673e1511b084e5b67ede1a579d86`

The controller adds `record_version` and `status`, then applies the same 512-byte limit at [controller line 1338](/D:/project/scrapping-999/scripts/p02_r8_research_export_controller_r21.py:1338). A valid 475-byte sidecar becomes a 514-byte persisted record.

Safe fixture reproduction, exit **0**:

```text
valid_schema True
worker_sidecar_bytes 475
read_status CAPTURED
persist ERROR WORKER_DIAGNOSTIC_SIZE_LIMIT
fixture removed
```

Reproducer fields: `OPTIONAL_FEATURE_COUNTER_SCHEMA_MISMATCH`, `CLOSED_VALIDATION`, all six expected segment counts, `source_rows=74698`, `source_bytes=268435456`, `candidate_pairs=250000`. All satisfy current schema bounds. In orchestration this unnecessarily triggers protected-output retention; inherited R20 safeguards prevent sidecar deletion.

Minimal correction: reconcile the sidecar and persisted-envelope budgets and test every rule ID with maximum valid metrics through actual read/persist functions.

Fresh checks:

- **PASS:** inline hash verification/in-memory compilation, exit **0**; all **42 source pins and six snapshot pins match**; complete 11-entry runtime map computed.
- **PASS:** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_export_worker_r7_diagnostics scripts.tests.test_p02_r8_r21_real_export_controller -v` — exit **0**, 49 run, **48 passed**, one Windows symlink privilege skip, 9.457 seconds.
- **PASS:** R21 `--preflight-only`, exit **0**; Docker/database/runtime authorization false.
- **PASS:** `scripts/update_progress_artifacts.py --check`, exit **0**, 47 requirements.
- **ERROR:** initial reproduction using default OS temporary directory encountered sandbox filesystem denial; repeated successfully in a disposable workspace fixture.

The inspected delta preserves R5 algorithm and R20 isolation/retention guards. All 37 static error messages map to fixed IDs; unknown text/classes collapse to closed labels. Synthetic worker runtime and actual controller orchestration regressions pass, but omit the envelope boundary above.

**No R21 grant or runtime command approved.** Docker, network, DB, key contents, dump body and real export were **NOT RUN**; actual export success and R20 failure cause remain **UNVERIFIED**. No permanent repository changes made.

Delivered to Coordinator; no migration reviewer currently exists for direct routing.
