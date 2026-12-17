# Codex prompts — Greenfield

Эти файлы — готовые запросы для **отдельных** Codex-чатов. Скопируй содержимое нужного файла как сообщение в Codex. Запуская следующий этап, предъявляй сохранённые в репозитории результаты предыдущего.

1. `01_GOALS_WRITER.md` — Codex чат A. Начни с user-authored `docs/idea-brief.md` или предоставленного описания идеи.
2. `02_GOALS_REVIEWER.md` — новый Codex чат B, по возможности read-only. Он возвращает отзыв в чат, writer сохраняет дословно. Затем владелец проекта утверждает/отклоняет цели.
3. `03_PLAN_WRITER.md` — новый/продолженный writer-чат C после явного подтверждения цели.
4. `04_PLAN_REVIEWER.md` — новый read-only чат D. Затем владелец утверждает план.
5. `05_BOOTSTRAPPER.md` — writer-чат E; создаёт матрицу и устанавливает skills/validators безопасно.
6. `06_BOOTSTRAP_REVIEWER.md` — новый read-only чат F, проверяет consistency/smoke placeholder/evidence/traceability.
7. `07_MILESTONE_EXECUTOR.md` — writer-чат G, выполняет M0.
8. `08_MILESTONE_REVIEWER.md` — новый read-only чат H, решает Exit Gate M0.

Если named custom agents доступны, имена: `project_planner`, `planning_reviewer`, `project_bootstrapper`, `milestone_executor`, `milestone_reviewer`. Но `spawn_agent` нельзя имитировать. Сами промпты работают независимо от механизма именованных ролей.

Каждый review проводится над явно указанным branch/HEAD, `git status` и версиями проверяемых файлов. Reviewer самостоятельно читает исходные данные, а не полагается на handoff автора.
