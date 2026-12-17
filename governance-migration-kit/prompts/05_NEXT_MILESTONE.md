# Codex ongoing controlled development, independent gate in Codex

Main Codex Coordinator reads `AGENTS.md`, goals, requirements, current implementation milestone, PROJECT_STATE and acceptance. Delegate bounded product implementation to worker or specialist; run relevant safe tests/smoke and update real evidence. Never self-declare COMPLETE.

Next spawn FRESH `milestone_reviewer` with current milestone ID and original source paths, not the implementation author's assertions. Wait. Record returned verdict verbatim in `docs/governance-reviews/milestone-review.md`. On FAIL -> targeted corrective pass by worker, then a different/fresh milestone_reviewer. Only PASS with completed Exit Gate permits coordinator to record COMPLETE and move to next milestone.

Do not automatically push/merge/deploy or run expensive/production checks. Preserve immutable original Goal/SC/REQ unless explicit owner change is approved and documented.
