**R7 safety verdict: APPROVE runtime authorization** for contract SHA-256 `817e8dccdc0bdde244ec10288a5768d589e8745229773b8cb0531a2a8e1cf18e` (215 pinned inputs), subject to the Coordinator’s separate exact grant.

The R7 diff adds bounded failed/cancelled HTTP outcomes on the existing loopback detail route. The latch is released in `finally`; the server gate is capped at 3 seconds and job completion polling at 4 seconds. The scenario checks that listing and history tables remain unchanged. The harness confines PostgreSQL to tokenized disposable databases on tmpfs, shares the runner’s `network=none` namespace, and applies bounded deadlines. I found no new external route or broader write target, and no EV-001 safety finding.

**Runtime remains NOT RUN.** The offline preflight exited 2 as expected and reported `status=NOT_RUN`, no errors or unavailable prerequisites, 215 inputs, and `runtime_executed=false`. This is not a smoke PASS.

Checked revision: `623f3d494d864e529a3f032c93646ecfe3ef37e5`; R6 contract SHA-256: `e343dd6101c4242d14c96003c981a9387aaab277e339af9eb52234c035ffbd2f`. The worktree had 173 status entries; R7’s pinned paths and hashes passed preflight.
