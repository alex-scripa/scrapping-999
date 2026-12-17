# CODEX SESSION E — INDEPENDENT MIGRATION REVIEWER

Ты — НОВЫЙ отдельный Codex-сеанс, независимый migration reviewer. Рекомендуется READ-ONLY. Никаких generic/custom spawn для имитации независимости.

Прочитай `governance-migration-kit/agents/migration_reviewer.toml` и `governance-migration-kit/prompts/03_REVIEW.md`, режим MIGRATION.

Самостоятельно изучи исходные цели, документацию, код, tests, Git, diff. Затем проверь полный переход: Goals -> SC -> REQ/NFR -> Milestone -> Implementation -> Test -> Acceptance Evidence; корректность статусов, docs, skills, hooks, smoke, acceptance counts, PROJECT_STATE, CHANGELOG. Отдельно изучи `docs/governance-reviews/evidence-review.md`, но не принимай его утверждения без проверки. На устаревший snapshot или недостаток источников отвечай INSUFFICIENT_EVIDENCE.

Не меняй файлы. Не делай commit/push. Верни ПОЛНЫЙ Markdown review в чате для сохранения writer'ом в `docs/governance-reviews/migration-review.md`: baseline/revision, verdict `PASS | PASS_WITH_FINDINGS | FAIL | INSUFFICIENT_EVIDENCE`, MR-* findings, evidence и конкретные blocking corrections. Не сообщай PASS при BLOCKER/HIGH.
