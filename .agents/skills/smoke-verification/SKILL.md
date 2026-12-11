---
name: smoke-verification
description: When configuring or executing smoke tests, verify a short safe deterministic vertical critical path.
---

# smoke-verification


## Trigger
Configuring `scripts/smoke.sh`, changing critical path, before milestone closure.

## Procedure
1. Read `docs/testing.md` and examine existing tests/commands.
2. Choose an isolated vertical critical path using small fixtures and no production/real funds/external secrets.
3. Enforce non-zero exit code for missing prerequisites/failure and explicit expected outputs.
4. Run smoke only after its safety and resource impact are known.
5. Record exact command, exit code, timestamp, branch/SHA, artifact path. `NOT RUN`/`NOT CONFIGURED` is not PASS.
6. Smoke does not replace unit/integration/regression/full checks.

## Output
`SMOKE PASS/FAIL/NOT CONFIGURED/NOT RUN` plus details and limitations. Do not synthesize evidence.
