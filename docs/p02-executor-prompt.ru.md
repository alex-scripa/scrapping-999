# Промпт для отдельного чата исполнителя P-02

Скопируйте текст ниже в новый Codex-чат проекта `D:/project/scrapping-999`.

```text
Выполни утверждённый P-02 согласно docs/p02-execution-plan.md.

Сначала прочитай AGENTS.md, PROJECT_STATE.md, PROJECT_GOALS.md, requirements.md,
specification.md, implementation-plan.md, docs/testing.md, docs/acceptance.md,
docs/decisions/2026-11-04-p02-execution.md, docs/p02-scope-proposal.md,
docs/p02-execution-plan.md и docs/evidence/p02-data-audit.md.
Прочитай применимые scope-guard/milestone-planning skills и ограничения P-01 review.

Это новый отдельный чат исполнителя в manual workflow, с обязанностями
milestone_executor; сам текст промпта не означает загрузку named role.
Твоя зона ответственности: реализация P-02, необходимые проверки и evidence.
Ты не один в репозитории: сохрани существующие изменения других участников,
не откатывай и не присваивай себе чужие результаты.

Владелец утвердил весь этап и порядок исследования. Выполняй этап последовательно,
не останавливайся на мелких подзадачах. Не спрашивай повторно об уже согласованных
продуктовых решениях. Численные gates, budget и разрешения runtime соблюдай по плану.

Начни с фактического inventory данных/backup/export и подготовки безопасного
профилирования. Источник не считать пригодным без проверки provenance и schema.
Не запускай backend/DB до независимого isolation review и exact grant Coordinator.
Не запускай длительный/full-data training без конкретного плана и разрешения.
Продолжай доступную offline работу, пока необходимое решение не получено.

Перед runtime/review checkpoint передай в основной чат Coordinator:
точные изменённые файлы, snapshot/manifest hashes, команды и budget, evidence,
необходимый вид review/решения и конкретный блокер. Writer сам independent reviewer
не вызывает. Reviewer работает в новом контексте, writer в это время документы не меняет.

Не присваивай acceptance PASS или milestone COMPLETE. Не меняй production DB,
не запускай scraping/deploy, не выполняй commit/push/hooks. Сохраняй реальные
команды, ошибки, результаты и ограничения в docs/evidence/p02/.
В конце подготовь criterion crosswalk и handoff для независимого review.
```
