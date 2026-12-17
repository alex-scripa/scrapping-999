**Независимый migration boundary re-review — 2026-10-30, 12:46 UTC**

**VERDICT: PASS — только governance migration MGOV.**

MR-001 и MR-002 закрыты в части migration gates после нового явного решения владельца. Новых material findings нет. Продуктовая готовность, выполнение требований и разрешение выпуска этим verdict не подтверждаются.

**Проверенный snapshot**

Workspace `D:/project/scrapping-999`, branch `master`, HEAD:

```text
623f3d494d864e529a3f032c93646ecfe3ef37e5
```

Независимо пересчитаны все **536 entries** `docs/evidence/mr001-mr002-2026-10-30/after-snapshot.json`: отсутствующих файлов и несовпадений **0**. Digest:

```text
c0ce4aa5aa3c8afba0295d108a348a0423d91e100af188792e6e09a4e307bc91
```

Полное текущее non-ignored дерево, включая сам `after-snapshot.json`: **537 файлов**, digest:

```text
32cadb23693d6e6fdc476bc273331717636c1d1c0b1519ce94a0c5cbf223af0b
```

Алгоритм: существующие уникальные пути `git ls-files --cached --others --exclude-standard -z`, Python sorting, SHA-256 последовательности UTF-8 `path + NUL + lowercase file SHA256 + LF`. Повторный замер полного дерева совпал. Index пуст; commit/push отсутствовали.

**Authority и MR findings**

**MR-001 — CLOSED для migration; продуктовое обязательство сохранено.** Прямая цитата владельца из задания Coordinator совпадает с `docs/decisions/2026-10-30-governance-boundary.md`:

> Утверждаю оба пункта: завершаем governance отдельно, оставшиеся продуктовые проверки переносим в первый этап стабилизации.

Новое решение явно изменяет MGOV-6. `implementation-plan.md`, дополнение migration plan и восьмистрочная mapping-таблица `docs/testing.md` сохраняют весь оставшийся обязательный набор:

- sale/rental transitions и sale/daily/monthly coverage;
- spaced 404 confirmations, restoration, network failures;
- source-vs-FX events;
- frozen dataset и воспроизводимость;
- queue recovery ownership, terminal states/idempotency;
- discovery checkpoints;
- server sorting/pagination/NULL;
- keyboard/default/direction table controls.

Все проверки обязательны в **первом этапе стабилизации**, учитываются в proposed P-01 и блокируют его закрытие, product release и «Выполнено» соответствующих требований до успешного executed evidence и независимого product review. Они не waived, не N/A и не DONE. Полный product regression после owner amendment больше не prerequisite принятия governance.

**MR-002 — CLOSED для migration.** MGOV-4 теперь проверяет подтверждённую владельцем границу **MGOV-only**. Формальный product milestone, scope/start, порядок, инфраструктура и security остаются OP-10 OPEN после baseline. Название P-01 обеспечивает учёт обязательств и не разрешает запуск всего proposed scope.

Источник нового решения обозначен честно: текущий root-chat, передача Coordinator, точная цитата; экспортированный message ID не заявлен. Историческая U/F transcription сохраняет прежние ограничения provenance.

**Независимые проверки**

Прочитаны AGENTS, policy, canonical documents, owner decision, исходный FAIL, assessment/evidence reviews и correction artifacts. Самостоятельно проверены:

- assessment **APPROVE** и bridge: **332 файла**, digest `8089c1aedc456066a83680c9542e3c1a01d52f5f385334b5fba77e26c7c3bae0`;
- исторический approved migration plan сохранён префиксом **36678 bytes**, SHA-256 `64124d409d7fb52da84e6ef6233fc87a8842c264be95c807e3a14e6b57d768a2`;
- correction изменила ровно шесть заявленных существующих документов; удаления отсутствуют, остальные before paths неизменны;
- **204 backend/frontend/ml paths плюс оба Compose** совпадают с входом fixture harness; production/config/schema drift отсутствует;
- исходный migration FAIL, прежние evidence и независимый runtime review неизменны;
- **47 уникальных requirements**, без потерянных IDs; **10 SC**, orphan SC нет; primary milestone mapping согласован: P-01:22, P-02:7, P-03:12, P-04:6;
- все **47 acceptance summary statuses — «Неподтверждено»**; acceptance и requirements correction не меняла;
- восемь skills и 11 roles совпадают с kit; TOML разбираются; policy byte-identical kit; AGENTS сохраняет sorting rules и разделение ролей; `core.hooksPath` не установлен.

Статические источники подтверждают сохранённые gaps: discovery API cutoff/cleanup retention и active-only SALE dataset с `historicalReplayAvailable=false`. Новые numerical/ML/availability решения не внесены; OP-01…10 остаются OPEN.

**Evidence и команды**

Согласен с `fixture-runtime-evidence-review.md`: **VERIFIED_NARROW_SMOKE**. Независимо пересчитаны run input digest `da77456b…00cc159`, contract/grant hashes и все **14 output entries**, output manifest SHA-256 `27d1d848681695bab4cb046c3813ba5887f40d5db849acf3599435d7581efe11`.

XML и Maven events согласованы: **15 safety + 2 main tests**, failures/errors/skipped **0**, exit **0**. Прочитанные assertions покрывают real upsert→HTTPS detail/BNM→persistence→GET API и отдельный cutoff-before-cleanup **2→1**. Inspect/events подтверждают runner `network=none`, PG в runner namespace, отсутствие host binds/published ports и два teardown exit **0**.

Свежие собственные команды:

| Проверка | Exit |
|---|---:|
| `python -B scripts/update_progress_artifacts.py --check` | 0 |
| `python -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline` | 0 |
| Независимые hash/XML/event/traceability audits | 0 |

Runtime, Docker, Maven, backend/БД и сеть повторно не запускались. Файлы не изменялись.

**Граница принятия**

Этот PASS разрешает Coordinator принять governance baseline и сохранить verdict дословно отдельным report, сохранив исторический FAIL. Он не закрывает product acceptance, P-01…04, retention/F13, historical/rental training, OSM coverage или OPEN decisions. Product implementation/runtime требуют отдельного разрешённого scope; выпуск заблокирован обязательствами первой стабилизации.
