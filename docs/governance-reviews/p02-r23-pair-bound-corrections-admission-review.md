**APPROVE one bounded research-only R23 export attempt**, conditional on a fresh exact one-use Coordinator grant and the existing fixed protected-key path passed verbatim. This verdict applies to the verified working-tree bytes on dirty `master` at HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`.

| Exact artifact | SHA-256 |
|---|---|
| `scripts/p02_r8_research_export_controller_r23.py` | `c017dd393beb45e429dd2d22d09bfa00e2ce646cbc64864b6c9a55e699366d93` |
| `topology-contract.json` | `a78d3737b33e37cc179e7e9db15957abf2d2d21d1476b32d3db7049f9366c8ad` |
| `runtime-dependency-map-r23.json` | `a7eece6b1e0c31dcda864dbdd0684b8873baca5b458761be1258d1a9ae660b72` |

**EV-001.R23.2 and EV-001.R23.3 closed.** Both manifests now correctly pin the R5 file. The contract, map and validator agree on the external read-only HMAC key, generated database credentials and bounded aggregate failure evidence. The correction leaves the worker bind, ACL, isolation, cleanup and grant code intact. R6 keeps complete grouping and deterministic splits through 2,000,000 unique pairs and fails closed at 2,000,001. The 3 GiB worker memory limit, 0.5 CPU, 6,000-second deadline, 120-second cleanup reserve and 512/551-byte diagnostic limits remain in force.

**Nonblocking evidence findings.** EV-001.R23.4: The archived manifest has 25 matching entries covering 24 distinct files because one path appears with both separator styles. EV-001.R23.5: The inherited contract narrative says Unix-socket readiness, while the executing controller uses the stricter `pg_isready -h 127.0.0.1 -p 5432` gate.

- **PASS, exit 0.** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_research_export_r6 scripts.tests.test_p02_r8_export_worker_r8_diagnostics scripts.tests.test_p02_r8_r23_versioned_pair_controller scripts.tests.test_p02_r8_r23_versioned_package` ran 82 tests in 6.616 seconds. 81 passed and one Windows symlink-privilege test skipped.
- **PASS, exit 0.** `D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r23 --preflight-only` returned `READY_FOR_RE-REVIEW`, 21 verified runtime artifacts and `runtime_authorized=false`.
- **PASS, exit 0.** In-memory compilation of the three versioned scripts, SHA-256 audit of the 22 current source pins, three preserved source pins, 20 map source pins and archive entries, and `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` for 47 requirements.

The grant must bind all 21 runtime pins, the exact contract, input and resource limits, the owner scope and policy, this saved review’s path and hash, and a fresh token with valid timestamps and Coordinator/reviewer provenance. Run from the repository root.

```powershell
D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r23 --run --grant '<fresh exact R23 grant>' --key-file '<existing fixed protected-key path verbatim>' --owner-policy-approved
```

**NOT RUN:** Docker, network, database, key access, dump body, real data, export and the historical R7 suite. Its recorded failure remains historical. **UNVERIFIED:** Real pair total, Linux cgroup and full-pipeline fit, and export success. No permanent edits or acceptance changes. Delivered to Coordinator.
