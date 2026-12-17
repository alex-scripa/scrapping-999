**APPROVE for one tooling-only probe, requiring a new exact one-use Coordinator grant.** No export, database access, training, image pull or build is approved.

HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty working tree.

Verified hashes:

- Snapshot: `c6c7d689e0bb1b4739a9ac92bdf26f7b6227c819fc1493a096456287d00de35e`; **10/10 pins match**.
- Contract: `ba2408c2320b17be6e2553fa3d6de9169e838e9310a4fc727e26f92e6c1342ec`.
- Runner: `bd025853b87afc7aca0d44d0080435f48f8e06436853d6891961ac85f34cb5f1`.
- Helper: `2015e6ffd14b3dc1bbe8d120463b8a1ebaba9ea199b072c0baa1c49d7af8f532`.

Prior findings **EV-001–004 closed for this bounded probe preparation**:

- Image inspection now passes the complete Go template as one argument.
- Recovery requests full IDs, requires exact ownership labels and identity, refuses ambiguity, and preserves cleanup outcomes.
- Pinned startup metadata declares only the PG volume; PG receives the exact 64 MiB tmpfs, geo candidates receive no added mounts. Healthchecks are explicitly disabled and inspected before/after start. Cleanup targets one exact container ID using `rm --force --volumes`.
- Generated shell source has valid-looking `if/elif/else/fi` structure without the previous dangling separator; embedded Python compiles. Full POSIX parser execution remains **NOT RUN in this review**; structural/tokenization checks do not constitute parser verification.

Current checks:

| Command/check | Observed result |
|---|---|
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_tooling_probe -v` | Exit **0**, 10 tests, OK |
| `D:/Miniconda3/python.exe -B scripts/p02_r8_tooling_probe.py --preflight-only` | Exit **0**, `READY_FOR_ISOLATION_REVIEW_ONLY` |
| Independent pin/argv/tokenization/embedded-Python compile check | Exit **0**, 10/10 pins |

Mocks use the actual contract and cover success, isolation failures, ambiguous recovery and failure receipts. Actual daemon configuration and image tooling inventory remain **UNVERIFIED / NOT RUN**, to be established by the granted probe.

No Docker, containers, DB, downloads, builds or document/product edits performed. Delivered to Coordinator; no `migration_reviewer` agent was present.
