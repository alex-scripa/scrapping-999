**BLOCK — EV-001.R19.1: diagnostic persistence failure still deletes the original sidecar.**

Reviewed dirty HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, bound to the packet’s working-tree hashes.

At controller lines 540–542, `persist_worker_failure()` failure becomes `PERSIST_FAILED`, but cleanup continues. A safe synthetic fault injection into the existing orchestration fixture confirmed:

```text
worker_failure_evidence: PERSIST_FAILED
cleanup.output: EXACT_OWNED_OUTPUT_CLEANED
cleanup_error: null
original_output_exists: false
diagnostic_evidence_exists: false
```

The final receipt captured the diagnostic **after deletion**; durable capture before deletion was not guaranteed. If final receipt persistence also fails, the diagnostic is lost.

Minimal correction: require successful diagnostic persistence before deleting its original sidecar. On persistence failure, clean verified containers/control, retain protected output, and explicitly report evidence persistence failure and retention. Add regression coverage for diagnostic persistence failure and simultaneous final-receipt persistence failure.

Fresh checks:

- **PASS:** all 23 source pins and six verification snapshot hashes match.
- **PASS:** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_export_worker_r6_diagnostics scripts.tests.test_p02_r8_r19_real_export_controller -v` — exit **0**, 44 run, 43 passed, one Windows symlink privilege skip.
- **PASS:** controller `--preflight-only` — exit **0**, Docker/database/runtime authorization false.
- **PASS:** progress validator `--check` — exit **0**, 47 requirements.
- Fault-injection harness — exit **0**, reproduced the finding above; existing assertion failed as expected.

The closed 512-byte diagnostic schema, allowlisted codes, SQLSTATE-class reduction, export algorithm, and inherited isolation guards otherwise remain bounded in the inspected delta. R18 receipt remains a failed export with independently verified resource absence; its original cause remains unknown.

Exact R19 controller: `5ff918b9362f19e1c494c937ba0a4ac8c744c2bc84642533031bc53fb23559ae`; worker R6: `4d7e9ad6eb1d944b4adf5d7f2b932f9f7721e69c7282a160e6192712b4192965`.

**No runtime command approved.** Docker, DB, network, key contents, dump body and actual export were **NOT RUN**. No permanent edits made. Delivered to Coordinator; no migration reviewer currently exists for direct routing.
