# P-01: очередь, scheduler и checkpoints

Актуальный P-01 result: [VERIFIED_QUEUE_SCHEDULER_PACKAGE](governance-reviews/p01-queue-scheduler-result-review.md), [actual run](evidence/smoke-20261030T175435Z-072130e9/result.json):15safety+2main/0failures/errors/skips. GR-001 production requeue и EV-001-P01-QS-01 закрыты. Проверены controlled production methods и segment watermark restart/overlap, не real-clock recurring cron/per-page offsets. P-01 IN_PROGRESS; старые NOT RUN/OPEN GR-001 ниже исторические.

Status: IN_PROGRESS, 2026-10-30. Decision: IN_SCOPE. Основание: [P-01 execution](decisions/2026-10-30-p01-execution.md), команда владельца перейти к следующему пункту, [GR-001 предыдущего review](governance-reviews/p01-availability-result-review.md). REQ-001/002/006/009/011, NFR-001/002/003; SC-001/002/004/008/009. Подтверждённые retention/version/availability пакеты сохраняются.

## Scope и обязательные результаты

- Проверить production rediscovery/refresh/requeue confirmed-inactive без прямого fixture UPDATE очереди в качестве доказательства этого шага. Реальная processing-цепочка после повторного включения должна восстанавливать корректно доступное объявление, сохраняя history/identity-review restrictions.
- Сохранить idempotent natural key и терминальные состояния при обычном discovery; refresh — отдельный явный production путь, а не безусловный сброс COMPLETED.
- Проверить stale heartbeat recovery, ownership очереди, невозможность чужого/завершившего lease завершить или повторно запустить работу, cancel/terminal states, повторное recovery без побочных эффектов.
- Проверить incremental/full discovery checkpoints: возобновление после ошибки/отмены/рестарта, успешное продвижение, отсутствие потери диапазона и необоснованного продвижения при failure, overlap/no-op/idempotency.
- Исправить доказанные дефекты минимально в пределах этих контрактов. Не утверждать новые численные расписания/freshness/ML thresholds; текущие настройки проверять как параметры, не новое owner SLA.

## Safety / verification / gate

Meaningful focused pure tests и compile; затем controlled disposable PostgreSQL fixtures и производственные service/repository методы на synthetic источниках. Scheduler следует вызывать контролируемо через production методы без включения фоновых loops и реальных999requests. Существующие HTTPS guards/strictTLS/exact URI и ownership/isolation сохраняются. WorkingDB/deployment/network downloads не входят.

Автор готовит/freeze source/contract/tests/evidence, но не запускает backend/DB до fresh независимого safety review и exact Coordinator grant. Если требуется отдельный bounded fixture case для30s budget, оформить явно с identity/lifecycle/лимитами перед review; не ослаблять guards и не расширять таймауты молча. Затем actual run/owned teardown и fresh независимый result/code review. GR-001 закрывает только reviewer по evidence. Это bounded package: полный P-01 ExitGate, другие OPEN и47acceptance не закрываются автоматически.
