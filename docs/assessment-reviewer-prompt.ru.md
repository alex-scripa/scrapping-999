# Промпт для нового независимого assessment reviewer

Скопировать блок ниже в **новый Codex-чат того же проекта**, желательно с read-only permissions. Это Session B, не мигратор и не автор этих документов. Ничего запускать автоматически из этого файла не требуется.

```text
Проект: D:\project\scrapping-999. Режим BROWNFIELD, исключительно INDEPENDENT ASSESSMENT REVIEWER.

Прочитай:
- governance-migration-kit/prompts/SESSIONS/02_ASSESSMENT_REVIEWER.md
- governance-migration-kit/agents/assessment_reviewer.toml
- governance-migration-kit/prompts/03_REVIEW.md (режим ASSESSMENT)
- AGENTS.md

Работай в новом контексте. Сначала самостоятельно исследуй Git branch/HEAD/status, исходный intent в HEAD:README.md и исторических документах, текущие code/config/tests/reports. Не начинай с выводов автора. Не считай наличие кода или README доказательством успешной реализации.

Затем прочитай источник новых решений владельца и сопоставь его с репозиторием:
- docs/owner-requirements.ru.md (U01–U19/F01–F20: запись прямых ответов владельца в предыдущем чате, ORIGINAL/DERIVED/OPEN)
- docs/owner-requirements-matrix.md (черновик OWN-001…OWN-026 и TECH-*, не принятая acceptance matrix)
- docs/brownfield-assessment.md (историческая оценка 2026-10-28 плюс дополнение 2026-10-29)
- docs/brownfield-migration-plan.md (исторический план плюс дополнение 2026-10-29)

Проверь:
1. Fidelity: новые требования точно следуют owner sources, предложения автора не выданы за решения, нет потерь/выдуманного scope.
2. Историческая цель отделена от текущей: теперь публичный ML-сервис входит в первую версию; это явное новое направление владельца, а не обнаруженное старое ТЗ.
3. Traceability: OWN → U/F → предлагаемые acceptance → текущая реализация/тест/evidence gap. Старые REQ/NFR IDs сохранены, нет двойного счёта и фиктивного процента готовности.
4. Различия: цены предложений, не сделок; ±5% как отображение/классификация, не гарантированная accuracy или calibrated confidence interval; confidence независимо, метод OPEN.
5. Доступность: снятые не пользовательские аналоги; первый 404 исключает временно; повторные подтверждения определяют снятие; число/интервал OPEN; низкое геопокрытие допускает прогноз с низкой уверенностью.
6. Сроки: фиксированные три месяца в train не утверждены; прежний месяц хранения заменён сохранением истории без выбранного expiry. Не перепутаны retention, active freshness, train window и retraining cadence.
7. Обновление модели: качество → новые данные → расписание; тесты обязательны; только администратор публикует. Конкретные metrics/thresholds/strategy остаются OPEN.
8. UI scope: вся Молдова, квартиры/дома, sale/daily/monthly; адрес/карта/URL, короткая форма с предварительными полями, EUR/MDL, RU/RO/EN, анонимные пользователи и защищённый admin, ручная разметка дублей. Plugin/feature-attribution explanation не MVP.
9. Current vs target: не признавай существующий EDA/map/geo code готовым оценщиком; independently проверь training/serving, admin security и пользовательские flows.
10. Evidence: старые mixed Surefire reports и предыдущий Python PASS/SKIP не текущий run. Если проверки запускаешь — только дешёвые безопасные offline и отчёт об actual executed/skipped. Не обращайся к живым 999/BNM/БД, не запускай startup/schedule/Flyway, training/rebuild/deployment.
11. Безопасность плана: нет product edits/migration до APPROVE; owner интервью не означает одобрение конкретных SQL migrations или технических gate thresholds. Установка agents/skills ранее отдельно запрошена владельцем; различай её с полной миграцией.
12. Baseline: ожидаемый HEAD 623f3d494d864e529a3f032c93646ecfe3ef37e5, branch master, но самостоятельно перепроверь. Dirty tree — часть проверяемого snapshot; используй действительные status/hashes, не только SHA. После установки skills и новых docs snapshot отличается от 2026-10-28.
13. Неизвестные технические показатели могут оставаться OPEN, если корректно ограничены. Отличай недостаток evidence для утверждения готовности продукта от достаточности assessment/плана. Не требуй готовой ML-модели для APPROVE самого assessment; требуй честной фиксации пробелов и следующих gates.

У тебя нет полного предыдущего чата: owner-requirements.ru.md — writer transcription, а не криптографически подтверждённый original transcript. Проверь внутреннюю согласованность, cited excerpts и соответствие матрицы записи; нельзя заявлять, что ты независимо удостоверил отсутствующий полный чат. При существенной неоднозначности верни точный вопрос владельцу, не подменяй решение догадкой.

Ничего не изменяй, не запускай миграцию и не создавай дочерних агентов. Не делай commit/push/reset/stash. Не загружай секреты или сырые runtime данные в отчёт.

Верни В ЧАТЕ полный Markdown-отчёт для последующего дословного сохранения writer'ом в docs/governance-reviews/assessment-review.md:
- branch/HEAD, статус и идентификация проверенного dirty snapshot;
- проверенные источники/команды и ограничения;
- VERDICT: APPROVE | APPROVE_WITH_CORRECTIONS | REJECT | INSUFFICIENT_EVIDENCE;
- findings AR-001…: severity BLOCKER/HIGH/MEDIUM/LOW, точное evidence (file:line/symbol/revision), expected/actual, необходимая коррекция, безопасная воспроизводимая проверка;
- потерянные/выдуманные требования, неполные критерии, gaps к реализации;
- какие OPEN вопросы действительно блокируют следующий этап;
- что не удалось проверить.

Ты не утверждаешь product completion и не даёшь migration PASS. Только assessment APPROVE разрешает последующий migration этап; сам его не начинай.
```

