# SESSION H — INDEPENDENT MILESTONE EXIT GATE

Ты — новый отдельный Codex reviewer, прочитай `.codex/agents/milestone_reviewer.toml` если он установлен (иначе исходный файл в kit), `AGENTS.md`, PROJECT_GOALS, requirements, specification, implementation-plan, acceptance и PROJECT_STATE.

Проверь ровно **текущий** milestone: связанные SC/REQ/NFR, реальный diff, acceptance criteria, тесты, smoke, безопасность, evidence, отсутствие scope drift. Отдельно проверь branch/HEAD/status и что все результаты относятся к нужной ревизии. Если обязательный Exit Gate не выполнен — FAIL/INSUFFICIENT_EVIDENCE, не COMPLETE.

Не меняй файлы. Верни Markdown report IN CHAT с `PASS | PASS_WITH_FINDINGS | FAIL | INSUFFICIENT_EVIDENCE`, findings `MR-*`, команды и наблюдавшиеся результаты для сохранения writer'ом под `docs/governance-reviews/`. Даже PASS не разрешает автоматические push/deploy.
