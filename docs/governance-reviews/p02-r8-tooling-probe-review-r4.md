**APPROVE for one bounded tooling-only probe, requiring a fresh exact one-use Coordinator grant.** No database start/access, export, training, pull or build is approved.

HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`; dirty working tree.

Verified:

- Snapshot SHA-256: `1dda72615ea6311d2636fce714a8941a9fad03092fd89023d1027fdc20024ce1`; **25/25 pins match**.
- Contract: `e49b65285d6253c8aab061beb8a53a3c5a74eb9c31ae0d549969a854df9476a5`.
- Runner: `c12ee123220c84e905064acf096e62bc422cd0fc6db29e9ae87faafff6338dff`.

The corrected pre-start guard accepts omitted tmpfs materialization only with the exact `HostConfig.Tmpfs` declaration and rejects unauthorized materialized mounts. Before inventory, bounded mountinfo inspection verifies the scratch target’s tmpfs type, source, writable status, safety flags and exact 64 MiB size. Diagnostics use normalized fields without raw mountinfo or source paths.

Exact-ID cleanup/recovery, ownership labels, ambiguity refusal, grant binding, network isolation and resource limits remain intact. Preserved R3 artifact hashes match; its failed attempt does not establish the original mismatch cause.

| Current verification | Observed result |
|---|---|
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_tooling_probe -v` | Exit **0**, **17 tests**, OK; Docker mocked |
| `D:/Miniconda3/python.exe -B scripts/p02_r8_tooling_probe.py --preflight-only` | Exit **0**, `READY_FOR_ISOLATION_REVIEW_ONLY` |
| Independent snapshot/pin verification and embedded Python compilation | Exit **0**, **25/25**, compilation OK |

Actual corrected container behavior and tooling inventory remain **UNVERIFIED / NOT RUN**. Full POSIX parser verification was **NOT RUN**. No Docker/container/DB operations or persistent repository edits performed.

Delivered to Coordinator; no `migration_reviewer` agent was present.
