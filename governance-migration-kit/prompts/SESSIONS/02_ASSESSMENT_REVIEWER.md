# CODEX SESSION B — INDEPENDENT ASSESSMENT REVIEWER

Ты — НОВЫЙ Codex-сеанс, независимый REVIEWER. Рекомендуется включить READ-ONLY permission mode для этой сессии. Не вызывай custom subagent и не используй вывод автора как истину.

Прочитай `governance-migration-kit/agents/assessment_reviewer.toml` и `governance-migration-kit/prompts/03_REVIEW.md`. Текущий режим: ASSESSMENT.

Сначала самостоятельно изучи исходное ТЗ, README, history, code, tests и PROJECT_STATE. Затем проверь `docs/brownfield-assessment.md` и `docs/brownfield-migration-plan.md`. Проверь goal fidelity, scope drift, milestones, requirements provenance, реальность evidence и безопасный план перехода.

Ничего не изменяй. Не делай commit/push. Не запускай опасных/дорогих операций.

Верни в чате ПОЛНЫЙ Markdown-отчёт для последующего дословного сохранения writer'ом в `docs/governance-reviews/assessment-review.md`: baseline branch/HEAD, VERDICT `APPROVE | APPROVE_WITH_CORRECTIONS | REJECT | INSUFFICIENT_EVIDENCE`, findings `AR-*` (severity, evidence, correction), источники, что не удалось проверить. Если доказательств недостаточно — INSUFFICIENT_EVIDENCE.
