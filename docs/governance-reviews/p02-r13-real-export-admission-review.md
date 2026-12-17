**VERDICT: APPROVE** for one bounded R13 research-only real export with a fresh, exact, one-use Coordinator grant and the existing fixed protected-key path.

```powershell
D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r13 --run --grant '<fresh exact grant>' --key-file '<existing fixed protected-key path verbatim>' --owner-policy-approved
```

The grant must pin this verbatim review’s path and SHA-256, contract `bf599622a2480b17735d953b5fc87e80d8ad144098e9299e378dd6911908e7f9`, controller `9f12fd169993206b14b9d4d5be1850ffa3706152eac9992c2816ed554e1b8e00`, and all 11 `runtime_artifact_pins` entries in [source-pins-r13.json](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r13-real-export-admission-corrections/source-pins-r13.json), SHA-256 `abf7a662def09e98c714e0073b08e62b512afd365215e46ed10531a7d97d4c4b`. Use the contract’s exact input, image, resource, network, owner policy and scope fields with a fresh token and UTC validity window. The caps include 6,000 seconds total and 250,000 candidate pairs. A failed run consumes the grant.

- **R12 blocking findings resolved offline.** R13 captures a validated `net:[digits]` namespace before bounded TCP readiness on `127.0.0.1:5432`. The timeout accepts integers from 1 through 120 and rejects booleans, floats, strings, nulls and out-of-range values. With PostgreSQL running and the worker still created, the regression exercises the production cleanup guards and confirms removal of the two exact synthetic IDs. If initial namespace capture fails while PostgreSQL is running, both identity and state guards run, removal is refused, and the receipt records `NOT_REMOVED_NAMESPACE_UNVERIFIED` and cleanup failure. The source diff carries forward topology, mounts, credential and ACL rules, SQL, caps and grant validation.
- **EV-001, nonblocking.** The handoff cites `snapshot/p02-r12-real-export-admission-review.md`, which does not exist. The verified R12 BLOCK is at [snapshot/docs/governance-reviews/p02-r12-real-export-admission-review.md](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r13-real-export-admission-corrections/snapshot/docs/governance-reviews/p02-r12-real-export-admission-review.md).

`master` HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty tree, with the R13 controller, test and packet untracked.

| Independent check | Observed result |
|---|---|
| `D:/Miniconda3/python.exe -B -` manifest, pin and in-memory compile check | Exit 0. 62/62 entries matched their working or archived originals, 11/11 runtime pins matched including separate TOC text, and both sources compiled. Manifest `552adac2979421b4ddc2ce488755882d4fd46120ce22a41011f30f8e3327830e`. Test SHA-256 `779bf10199bd0c5ae23a53c380baeb05564091ba1e10f9deeffb6bc4c4725b5d`. |
| `git diff --no-index` on R12 and R13 controllers | Exit 1 with the expected source differences. |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r13_real_export_cleanup -v` | Exit 0. 28 PASS, 1 SKIP due to Windows symlink privilege. |
| `D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r13 --preflight-only` | Exit 0. `READY_FOR_RE-REVIEW`, `runtime_authorized=false`. |

Real smoke and export, Docker, database and network are **NOT RUN**. Actual mounts, restore, projection, credential and ACL behavior, and teardown are **UNVERIFIED** for the proposed run. The protected key, dump body and real rows were outside this review. The review made no permanent writes. Product acceptance remains with the independent evidence gate.
