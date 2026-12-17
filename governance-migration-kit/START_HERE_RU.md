# Универсальный старт: выбрать один из двух режимов

- **Новый проект (GREENFIELD):** `GREENFIELD_WORKFLOW.md` → `prompts/GREENFIELD/README.md` → `01_GOALS_WRITER.md`. **Первое действие — написать авторский brief и согласовать Goal + Roadmap.** Нельзя сразу создавать код или считать шаблоны реальным ТЗ.
- **Частично готовый проект (BROWNFIELD):** `prompts/MANUAL_CODEX_SESSIONS.md` → `prompts/SESSIONS/01_ASSESSOR.md` → независимый review → migration. Подробный старт в `README.md`.

Оба сценария используют **Codex only**. Нет именованных custom subagents в runtime? Работай через разные чаты Codex, а не блокируй работу. Reviewer должен иметь отдельный контекст и, если доступен, read-only sandbox.

В обоих сценариях источники истины и права:
1. Исходный запрос/brief и явные утверждения владельца проекта.
2. Принятые PROJECT_GOALS/requirements/specification/plan, с историей согласований.
3. Код/tests/reports — доказательства реализации, не полномочие менять Goal.
4. AGENTS.md + skills — правила процедуры, не источник новых продуктовых требований.

После baseline milestone закрывается **только** на основании реальных тестов и независимого review PASS.
