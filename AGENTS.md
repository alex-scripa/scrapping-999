# Правила для будущих изменений

## Таблицы интерфейса

- Каждая таблица данных должна иметь сортировку по содержательным столбцам и явный порядок по умолчанию.
- Для новой таблицы выбери естественный стартовый порядок (например, самые новые события, сначала старые объявления или наибольшие проблемы качества) и покажи направление сортировки.
- На серверно-пагинируемых данных сортировку выполняй на сервере через allowlist полей; не сортируй только текущую страницу в браузере.
- Пустые значения оставляй в конце в обоих направлениях сортировки.
- Заголовки сортировки должны быть доступны с клавиатуры и иметь понятное визуальное направление.

## Codex governance — BROWNFIELD

Цели и явные решения владельца выше процедурных предложений skills. Канонические документы: PROJECT_GOALS.md, requirements.md, specification.md, implementation-plan.md, docs/acceptance.md, PROJECT_STATE.md. Сначала читать актуальное состояние и OPEN; code existence не evidence выполнения.

Политика: docs/codex-collaboration.md (копия governance-migration-kit/COLLABORATION_POLICY.md). Writers и reviewers раздельны: governance_assessor → assessment_reviewer → governance_migrator → evidence_verifier → migration_reviewer; исправления governance_fixer только по findings. Product milestone_executor и milestone_reviewer применимы после принятой baseline и отдельного разрешённого scope. Нельзя самостоятельно объявлять acceptance PASS или product COMPLETE.

Владелец 2026-10-30 разрешил orchestration: основной Codex-чат Coordinator создаёт именованные роли .codex/agents/*.toml через реальный agent_type. Writers работают последовательно; reviewer всегда новый, с fork_turns=none, проверяет repo sources и точный snapshot независимо от выводов автора. Writer и reviewer не работают одновременно над mutable docs; writer сам независимый review не вызывает. Coordinator сохраняет ответы reviewer дословно. Manual sessions по governance-migration-kit/prompts/SESSIONS/ сохраняются fallback: каждый writer/reviewer — новый отдельный Codex-чат; Session C не вызывает subagents. Не имитировать загрузку named role. Role text не создаёт read-only sandbox.

Skills применять по задаче: requirements-reconstruction для provenance; milestone-planning для gates; acceptance-audit перед docs/acceptance.md; smoke-verification для smoke; scope-guard перед product изменениями; reviewer-corrections для findings; harness-lessons только для явно разрешённых instruction experiments. Пути: .agents/skills/<name>/SKILL.md. project-goal-discovery предназначен для нового проекта и не заменяет brownfield owner source.

Проверки: D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --write-summary, затем --check; реальные результаты хранить в docs/evidence/. Валидатор не принимает продукт. Hooks только opt-in после review, core.hooksPath автоматически не менять. Нет commit/push без разрешения. Backend/БД smoke блокирован до disposable fixture окружения и проверенной независимой изоляции discovery cleanup; scraping.schedule.enabled=false недостаточно.
