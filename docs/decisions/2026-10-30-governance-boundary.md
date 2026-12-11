# Решение владельца: граница governance и обязательная стабилизация

Дата: 2026-10-30, Europe/Bucharest. Источник: явное сообщение владельца в основном Codex root-чате после [migration review FAIL, MR-001/MR-002](../governance-reviews/migration-review.md); Coordinator передал writer точную цитату и два непосредственно предшествовавших пункта. Это запись нового решения из текущего root-чата, не восстановленный исторический brief и не изменение прежних owner U/F answers. Отдельного экспортированного transcript/message ID нет; authority и предел источника указаны явно.

Прямая цитата владельца:

> Утверждаю оба пункта: завершаем governance отдельно, оставшиеся продуктовые проверки переносим в первый этап стабилизации.

Утверждённые два пункта, на которые отвечает «оба»:

1. Граница текущей migration — **только governance MGOV**. Формальный product milestone выбирается после accepted governance baseline. Product OP-10 (scope/порядок/infra/security) не становится prerequisite принятия governance и остаётся OPEN для продукта.
2. Оставшиеся sale/rental transitions, 404 spaced confirmations/restoration, source-vs-FX events, frozen dataset, queue recovery ownership/checkpoints, server sorting/pagination/NULL и keyboard table controls **обязательны в первом этапе стабилизации**. До их успешного исполнения и независимого подтверждения соответствующие требования не получают «Выполнено», продукт не выпускается.

Это явно принятое изменение migration gates MGOV-4/MGOV-6, а не writer waiver/N/A или объявление full regression DONE. Предыдущий [migration FAIL](../governance-reviews/migration-review.md) сохраняется дословно; подтверждение correction и новый verdict требуют fresh independent review. До этого baseline остаётся BLOCKED / pending review.

MGOV-4 теперь проверяет owner-confirmed governance-only boundary и сохранение future product scope OPEN. MGOV-6 для migration требует governance validator/traceability и независимо подтверждённый bounded isolated smoke: [actual result](../evidence/smoke-20261030T102452Z-49e20c3e/result.json), [VERIFIED_NARROW_SMOKE](../governance-reviews/fixture-runtime-evidence-review.md). Выполненные 15 safety + 2 main tests не заменяют перенесённый regression и не доказывают выполнение всех REQ.

Учёт первого этапа стабилизации — существующий proposed [P-01](../../implementation-plan.md#p-01--первый-этап-стабилизации--data-contracts--reliable-evidence), [точная mapping checks→IDs](../testing.md#перенесённый-обязательный-regression--первый-этап-стабилизации). Обязательность этих checks в первом этапе утверждена этим решением; весь product scope, конкретные реализации/команды и запуск P-01 ещё требуют отдельного разрешения после принятия baseline. Новые ML/confidence thresholds, «3 месяца», policy3/24h или иные OP-01…10 решения не утверждены. Retention/F13, historical/rental training, OSM и остальные product gaps сохраняются.

Requirements и acceptance не переписываются: все 47 статусов остаются «Неподтверждено». Решение не разрешает product implementation, runtime, deployment, commit/push или hooks. Independent reviewer, а не writer, решает MR-001/MR-002 и migration acceptance.
