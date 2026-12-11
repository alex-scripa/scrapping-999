**BLOCK** — exact R5 snapshot reviewed; no runtime authorization or migration acceptance.

Revision: `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty working tree. Manifest SHA-256: `2683ea0c14968544b63c6bd130fd89f938f53d1ebb286574847efc58deb9faac`.

Blocking findings:

- **EV-001.1 — FAIL: valid namespace probe always rejected.** Controller lines 603–608 emit `IF lo` but search for a separate line exactly `IF `. Calling the production `verify_loopback_namespace` with its expected loopback-only shell output raises `LOOPBACK_NAMESPACE_PROBE_INVALID`. This also prevents namespace-verified cleanup. Existing tests replace this production method.
- **EV-001.2 — FAIL: successful export deleted during cleanup.** Controller lines 802–804 include `research-export.json` and `manifest.json` in `removals` regardless of `remove_export`. Direct synthetic invocation of production `cleanup_output(..., remove_export=False)` left only `.ownership.json`. Orchestration can nevertheless record `SUCCESS_OUTPUT_RETAINED` and return success. The mock cleanup correctly retains the files, concealing the production defect.
- **EV-001.3 — source defect; DB behavior NOT RUN: bootstrap inherits global read-only mode.** PostgreSQL is started with `default_transaction_read_only=on` at line 548. The initialization SQL creates the reader role, and `restore_once` performs a database restore, without a bootstrap read-write override. These required writes conflict with that server default. Reader-specific read-only configuration already exists in `create_reader.sql`; bootstrap initialization and restore need explicit treatment.
- **EV-001.4 — FAIL by source inspection: cleanup reserve checked against the wrong deadline.** Line 262 defines `cleanup_deadline` as the total deadline minus 120 seconds. Lines 377–378 therefore mark cleanup failed when it uses the reserved interval, although `_run` explicitly permits cleanup until the total deadline. The failure label `CLEANUP_RESERVE_EXCEEDED` does not describe the condition actually tested.

Fresh verification:

| Command/check | Observed result |
|---|---|
| `D:/Miniconda3/python.exe -B scripts/verify_p02_r8_r4_preservation.py` | Exit **0**; R5 **36/36**, R4 **31/31**, offline **7/7** hashes match |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r5_topology scripts.tests.test_p02_r8_r4_topology scripts.tests.test_p02_r8_research_export_worker scripts.tests.test_p02_r8_research_export` | Exit **0**; **54 tests**, OK |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_legacy_audit scripts.tests.test_p02_r8_tooling_probe` | Exit **0**; **56 tests**, OK |
| Controller `--preflight-only` | Exit **0**; `READY_FOR_RE-REVIEW`; runtime authorization false |
| Production-method offline probes | Namespace refusal reproduced; successful-output deletion reproduced |

The first combined probe exited **1** because the sandbox denied its default temporary directory. Repeating the cleanup probe in a disposable repository-local directory exited **0** and confirmed deletion. No persistent repository edits were made.

The proposed shared loopback namespace, HBA restrictions, separated credentials and reader grants are design evidence. Actual Docker namespace behavior, PostgreSQL initialization/authentication/grants, Windows ACLs, worker bind access and runtime cleanup remain **UNVERIFIED / NOT RUN**. No Docker, database, backup-body access, real export or key generation occurred.

Coordinator notified. No `migration_reviewer` agent was present. Routine corrections can proceed within the authorized correction scope; runtime still requires successful independent re-review, recorded owner policies and a fresh exact grant.
