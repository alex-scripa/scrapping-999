# Git Workflow for Controlled Milestones

- Small thematic commits; prefer isolated governance migration branch.
- Before altering repo check `git status`, branch and HEAD; don't destroy user changes.
- Push after finished and checked milestone, not after every tiny edit, subject to user approval.
- Before expensive or risky operations preserve reproducible baseline and seek authorization.
- No synthetic PASS, no invented CI/test runs, no secrets/large datasets in Git.
- Do not replace existing hooks automatically. `core.hooksPath` may point elsewhere.
- Independent reviewer controls governance baseline acceptance.
