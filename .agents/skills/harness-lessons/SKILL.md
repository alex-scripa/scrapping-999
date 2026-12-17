---
name: harness-lessons
description: When explicitly experimenting with Codex instructions, compare candidate skills on safe fixtures and record evidence-backed lessons.
---

# harness-lessons


## Trigger
Only explicit user-authorized evaluation of agent instructions; not a routine milestone gate.

## Procedure
1. Keep product requirements and acceptance unchanged.
2. Define fixed task fixture, model/executor, seed when meaningful, validation rules, time/cost constraints.
3. Compare baseline instructions with one candidate in isolated worktrees or copies.
4. Evaluate delivered correctness via independent tests/acceptance, not agent self-report; record failure modes and cost.
5. Update `docs/agent-harness/EXPERIMENTS.md` and `LESSONS.md` only with actual results; ask reviewer before adopting changed skills.
6. Do not launch full Harness² framework or disable sandbox automatically.

## Output
Evidence-backed proposed skill change, or `NO_ADOPTION` if inconclusive.
