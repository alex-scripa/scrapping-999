**BLOCK** — R6 corrects the four reported R5 defects, but two connected runtime issues remain.

Revision: `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty working tree. R6 manifest SHA-256 `828cad6ccdbd4915cc87357711299c7e14849873cef2f8e9a22f17f51586ff4e`: **14/14 entries match**. Separate handoff hash matches `d1462276684c2434bbc9a4c7f3ff025d96f2010c0c77ce5c25ace989f5755416`.

- **EV-001.5 — FAIL: execution grant omits the executing controller.** In `scripts/p02_r8_research_export_controller_r6.py:904`, `main()` constructs `pin_paths` containing `scripts/p02_r8_research_export_controller_r5.py`, but excludes `scripts/p02_r8_research_export_controller_r6.py`. `_check_grant()` compares the supplied grant against this incomplete dictionary. The separate review manifest correctly pins R6; the runtime grant check does not. An offline AST probe exited **0**, confirming `executing_r6_controller_is_grant_pinned=False`.

- **EV-001.6 — FAIL: failures before the worker canary cannot clean the running PostgreSQL container.** `orchestrate()` verifies and stores `pg_ns` before restore, but its `finally` cleanup passes only `canary.get("network_namespace")`. If restore fails, this is `None`; production `verify_namespace_for_cleanup()` raises `CLEANUP_NAMESPACE_CANARY_MISSING` whenever PostgreSQL is running. A synthetic restore-failure probe through actual `orchestrate()` and production namespace-cleanup logic exited **0**, reproducing:
  ```
  namespace: IDENTITY_OR_ROUTE_UNVERIFIED
  worker: NOT_REMOVED_NAMESPACE_UNVERIFIED
  postgres: NOT_REMOVED_NAMESPACE_UNVERIFIED
  output/control: RETAINED_CONTAINERS_NOT_CONFIRMED_REMOVED
  ```
  The mock PostgreSQL remained running and the worker remained created. The refusal avoids unsafe deletion, but a routine restore failure predictably leaves the restored database and credentials retained despite the earlier verified namespace.

Fresh checks, all using `D:/Miniconda3/python.exe -B`:

| Command/check | Actual result |
|---|---|
| `-m unittest scripts.tests.test_p02_r8_r6_corrections` | Exit **0**, **21 tests**, OK |
| `-m unittest scripts.tests.test_p02_r8_r5_topology scripts.tests.test_p02_r8_r4_topology scripts.tests.test_p02_r8_research_export_worker scripts.tests.test_p02_r8_research_export` | Exit **0**, **54 tests**, OK |
| `scripts/verify_p02_r8_r4_preservation.py` | Exit **0**; R4 **31/31**, R5 **36/36**, offline **7/7**, no mismatches |
| R6 controller `--preflight-only` | Exit **0**, `READY_FOR_RE-REVIEW`, runtime authorization false |
| Manifest, entrypoint-pin and early-failure probes | Exit **0**; findings above reproduced |

EV-001.1–4 are corrected at the offline/source level: production namespace parsing works; successful output survives `finally`; bootstrap write configuration is separated from reader read-only settings; cleanup uses the total deadline. Actual PostgreSQL behavior remains **NOT RUN**.

Full runtime safety is **UNVERIFIED**, and correction approval cannot advance to runtime while these findings remain. No Docker, database, backup-body access, real export, real key generation or persistent edits occurred. Historical preservation checks passed. Coordinator notified; no `migration_reviewer` agent was present.
