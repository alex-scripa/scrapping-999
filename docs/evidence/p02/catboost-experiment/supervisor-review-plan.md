# CatBoost synthetic supervisor canary — R3 review packet

Status: **OFFLINE_STAGE_PREPARED; OS PROBES NOT RUN; real training BLOCKED.** Independent review of the exact hashes and explicit Coordinator authorization are required before any AppContainer, Job Object, network, ACL-denial, timeout, or memory probe. The current code still keeps `--train` closed with `SUPERVISOR_ISOLATION_REVIEW_REQUIRED` before export/receipt access.

## Finding-specific corrections

- GR-001.5: approval text is accepted only as one whole exact verdict line, `VERDICT: APPROVE` (optionally bolded as `**VERDICT: APPROVE**`). `APPROVE-NOT-AUTHORIZED`, extra suffix text, multiple verdict lines, changed review/decision bytes, and changed artifact pins fail. The CLI no longer accepts a caller-selected `--grant` path. A fixed Windows `C:\ProgramData\Scrapping999\P02\CatBoostAdmission` store is required; its DACL must be protected, owned by SYSTEM or Administrators, and limited to SYSTEM/Administrators plus the current SID. The current SID gets read/execute on the root/grant, and exactly read/execute plus `FILE_ADD_FILE` on the consumed directory, with no delete-child. Grant fields bind one run ID to its exact export, receipt, report, launcher, full active Python environment snapshot, plan, artifacts, review, and limits. The grant is re-read with a strict byte cap before an exclusive marker is created. Missing store or ACL proof fails closed.
- GR-001.6: experiment plan now uses the same chunked bounded reader as export/receipt inputs. Active runtime pinning hashes the interpreter and every regular file under the active venv with file-count, total-byte, per-read chunk, mutation, and wall-time bounds. No claim is made that this in-process check provides OS isolation.
- GR-001.7–8: preserve the reviewed R2-confirmed subgroup metrics and global group-integrity implementation and tests. No unrelated changes are in this packet.

## Exact offline staging

`ml/p02/catboost_supervisor.py --prepare-only` is an offline staging tool. It copies the pinned CLI, engine, staging tool, probe child, R7 validator, plan, dependency lock, wheel manifest, and literal synthetic fixture to `docs/evidence/p02/catboost-experiment/reviews/r3/staging/synthetic-canary-001/`, verifies each copied hash, and records the active interpreter/venv file-set hash. It creates two synthetic deny files and one empty 1 MiB-bounded parent report channel at `docs/evidence/p02/catboost-experiment/reviews/r3/canary-evidence/synthetic-probe.json`. It does not create a process, listener, AppContainer, Job Object, or network connection. A second prepare attempt fails instead of overwriting evidence.

The staged child only accepts synthetic modes: inspect, loopback/outbound denial, synthetic file read/write denial, short sleep, and bounded memory allocation. The child returns minimal JSON without IDs, model predictions, or source data. The parent must establish positive host access to both deny fixtures, apply AppContainer ACLs, launch suspended/atomically assigned to a no-breakaway Job Object, query token/job/limits before resume, collect bounded stdout, validate the schema, then save one result file through the parent-owned report channel. The child receives no report-directory create/delete rights. The separate smoke command uses the staged CatBoost CLI and the checked-in synthetic fixture only after every isolation canary passes.

The native Windows launch/probe operation is intentionally gated: the stage command prepares and pins the exact package for independent review; this packet has not run the OS probes and does not enable `--train`. Review the launch structure and ACL before issuing a separate exact-snapshot probe authorization. If the host cannot prove an AppContainer SID, atomic Job assignment, or any required access restriction, stop with no fallback.

## Fixed canary contract

- AppContainer has no network capabilities. Job uses 2-processor affinity, one active process, 128 MiB per-process and per-job memory ceilings for test probes, kill-on-close, no breakaway, and a 20-second monotonic watchdog. The 8 GiB CatBoost ceiling is not approached by the canary.
- Parent owns a loopback listener on `127.0.0.1:49173`; the child sends no payload. Outbound denial probes only `192.0.2.1:9` (TEST-NET-1), with no payload. Require an unambiguous OS access-denied result or independent filter event, not timeout/unreachable.
- Parent first reads both synthetic deny files. Child reads/writes them and must receive OS access-denied. Parent checks hashes remain unchanged.
- Memory child requests 256 MiB under the 128 MiB Job cap. Accept only a confirmed allocation denial/Job limit event, parent-observed child exit, and no surviving PID. Timeout child sleeps 30 seconds; require watchdog termination before that, whole-job exit, and no surviving PID.
- All child output is capped at 1 MiB. The parent validates a closed schema and writes only the single pre-created `canary-evidence/synthetic-probe.json` channel. No raw environment, file paths beyond fixed canary names, memory contents, or mount/source values are written.
- Exact cleanup uses the recorded process and Job handles and the fixed staging/report paths only. Check child PIDs are gone, report is the only allowed canary result, deny fixtures are unchanged, then remove exact temporary ACL grants and staging paths. No broad cleanup.

## Commands and artifacts

Offline stage command from repository root:

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -B -m ml.p02.catboost_supervisor --prepare-only
```

Offline regression command:

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -B -m unittest ml.p02.tests.test_catboost_experiment
```

The generated `reviews/r3/staging/synthetic-canary-001/stage-manifest.json` captures exact source hashes, runtime root/hash, interpreter hash, fixture hash, exact child argv for every probe mode, report path/limit, and the no-network/no-database boundary. Review the manifest and source hashes together. The exact review R3 snapshot is archived in `reviews/r3/archive/` (manifest SHA-256 recorded in `verification-r3-corrections.json`).

## Evidence boundary

Permitted before review: offline staging, deterministic hash checks, synthetic-only unit tests, and synthetic fit/predict smoke. Not performed: AppContainer/Job creation, ACL mutation, network attempt, forced timeout/memory probe, real R8 export read, key/receipt access, database, final holdout, or real training. No acceptance status is changed; GR-001.5–6 remain subject to independent review, and P-02 stays in progress.
