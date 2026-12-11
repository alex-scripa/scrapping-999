**APPROVE — implementation only:** prepare a separate versioned package with `maximum_candidate_pairs = 2,000,000`, keeping 3 GiB worker memory, 0.5 CPU, 6,000 seconds, other caps and grouping/split semantics unchanged. **No runtime grant.**

Reviewed dirty HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`; approval binds the nine verified working-tree pins.

- **PASS, exit 0:** inline Python SHA-256 verification; all nine R23 pins match.
- **PASS, exit 0:** inexpensive in-memory harness check, 20 rows / five dense members: expected and observed pairs **10**, groups **16**, largest group **5**.
- Historical benchmark artifact agrees arithmetically: **1,749,385 pairs**, **204.429 s**, **970,543,104 bytes** peak Windows working set. Full benchmark **NOT RERUN**.
- R22 artifacts establish **74,698 rows**, **68,415,513 bytes**, exact six segment counts, and pair-limit failure. Actual candidate total remains **unknown, >250,000**. Historical cleanup records exact resources absent.

**EV-001.R23.1 — nonblocking evidence inaccuracy:** `resource-replan-r23.md` says the harness asserts observed/combinatorial equality. `synthetic_pair_benchmark_r23.py` only records both values; it contains no equality assertion. The saved values match independently. Correct the assertion or description before the next admission.

The measurement exercises **87.47%** of the proposed ceiling; observed working set is **30.13%** of 3 GiB. This supports bounded implementation, but provides **no proven full-worker safety margin**: Windows Python 3.14 differs from pinned Linux Python 3.12; working set differs from cgroup accounting; 0.5-CPU execution, decoding, validation and serialization remain unmeasured. Synthetic padding does not reproduce decoded real-schema allocation. Do not assume the real total fits. Preserve the 120-second cleanup reserve within the total deadline.

Next review must receive an exact pinned runnable snapshot containing:

1. New exporter, worker, controller and contract; preserved R5/R7/R22 history; complete runtime dependency/mount/hash map.
2. Consistent 2M enforcement, including controller `MAX_WORKER_FAILURE_CANDIDATE_PAIRS`, currently **250,000**.
3. Offline regressions for complete unique-pair accounting, exact boundary and overflow, unchanged grouping/splits, and actual parent diagnostic read/persist paths within existing byte budgets.
4. Fail-closed cap/time/OOM/output handling: no accepted partial export, truncation, sampling, automatic larger-cap retry or weakened cleanup.
5. Fresh independent admission review, then a separate exact one-use Coordinator grant with unchanged isolation, ACL, identity and cleanup gates.

**UNVERIFIED:** Linux/full-pipeline fit and real export success. Docker, DB, network, keys, real rows and persistent writes **NOT RUN**. Initial shell emitted a Conda profile initialization **ERROR**; subsequent checks used `login=false` and exited 0. No migration reviewer currently exists for direct delivery; report delivered to Coordinator.
