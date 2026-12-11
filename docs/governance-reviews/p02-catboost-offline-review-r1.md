**VERDICT: FAIL — пакет не готов к исполнению ограниченного эксперимента CatBoost.** Это частичный подготовительный пакет с работающим синтетическим preflight. P-02 остаётся IN_PROGRESS; пакет — READY_FOR_REVIEW с findings. Acceptance и COMPLETE этим review не назначаются.

Проверен frozen scope `ml/p02/` и `docs/evidence/p02/catboost-experiment/`. R8 ACL correction, Docker/runtime, ключ и реальные данные не проверялись и не запускались. Файлы не изменялись.

Основание: PROJECT_GOALS SC-006/007/009; P-02 scope и OWN-005/010/011/018, TECH-01/02/05; решения владельца от 2026-11-04 и 2026-11-05. Ближайшая цель — первый ограниченный исследовательский CatBoost experiment по development/validation; полный milestone gate этим review не оценивается.

**Подтверждённая проверка**

Команда:

```powershell
D:/Miniconda3/python.exe -B -m unittest ml.p02.tests.test_catboost_experiment
```

Результат: exit 0, **3 tests, OK**, 0.013 s. Использован синтетический in-memory fixture экспортера; временные файлы удалены тестами. Зависимости, сеть, DB и реальные export-файлы не использовались.

Preflight действительно проверяет независимо переданный SHA-256, совпадение receipt/key fingerprint, явное отсутствие final holdout и закрытую schema экспортера. Экспортер проверяет единицы target по сегменту, положительный EUR target, allowlist признаков, уникальность строк и отсутствие пересечения групп между split/sensitivity tiers. Выход preflight содержит агрегаты без row/group IDs. Это **не доказательство** отсутствия leakage в обучении: model call ещё отсутствует.

**GR-001.1 — BLOCKING: отсутствует исполняемый эксперимент**

- **Source:** `ml/p02/catboost_experiment.py:1`, `:114–117`; `experiment-plan.json:17–35`; `handoff.md`.
- **Command/result:** чтение actual source и указанный unittest. `--train` намеренно завершается argparse exit 2. Нет CatBoost fit/predict, baseline, вычисления метрик, bootstrap или результата эксперимента.
- **Minimum correction:** реализовать точную ограниченную train-команду с версионированным config и отчётом: шесть отдельных страт; train-only median baseline; matched geo/noGeo ordinary comparison и spatial diagnostic; MAE, medianAPE, WAPE; paired group bootstrap. Сохранять исследования без допуска к production.
- **Recheck:** fresh reviewer проверяет actual train path и синтетическое выполнение через реальный CatBoost в изолированной среде, включая fit/predict и отчёт. Реальные строки — после отдельного проверенного execution contract/grant.

**GR-001.2 — BLOCKING: зависимости не подготовлены для воспроизводимого запуска**

- **Source:** `dependency-plan.md:3–7`; `docs/evidence/p02/catboost-host-inventory.json`.
- **Command/result:** чтение файлов. Есть только предложенные direct pins `catboost==1.2.10`, `numpy==2.5.4`; нет полного lock, wheel hashes, wheelhouse manifest и import/CPU-smoke evidence. Inventory заявляет отсутствие пакетов. Публикация/совместимость предложенных wheels в этом offline review независимо не подтверждалась.
- **Minimum correction:** writer подготавливает проверенную полную dependency closure, совместимые exact wheels и SHA-256, воспроизводимую isolated installation-команду и evidence. Фраза «closure must be completed in an independent review» неверно передаёт reviewer работу автора: reviewer проверяет готовую closure.
- **Recheck:** exact manifest/hashes; установка из локального wheelhouse в disposable venv с `--no-index --require-hashes`; `pip check`, версии импортов и bounded synthetic CatBoost CPU smoke. Рутинная подготовка lock не требует нового решения владельца по уже разрешённому scope.

**GR-001.3 — BLOCKING documentation finding: повторно открыт уже принятый research-only допуск**

- **Source:** `experiment-plan.json:37`; `handoff.md:10`; старый `docs/p02-experiment-protocol.md:10,27`; поздний `docs/decisions/2026-11-05-p02-catboost-execution.md:5–13`; AGENTS.md.
- **Command/result:** сопоставлены оригинальные документы. Старый протокол исключает UNKNOWN_LEGACY. Позднее решение разрешает исследовательскую выборку R8 по принятым R7 правилам и ограниченный CatBoost experiment с географией/без неё. AGENTS прямо устанавливает приоритет целей и явных решений владельца.
- **Minimum correction:** записать эту precedence и ограниченное research-only исключение; сохранить UNKNOWN_LEGACY, кандидатный характер групп и отсутствие production-admission claims. Удалить требование повторного решения о том же исследовательском допуске.
- **Recheck:** документы последовательно разделяют разрешённое исследование и непринятый model/production admission. Новый exact execution/safety review остаётся необходимым; повторное owner approval прежней legacy policy — нет.

**GR-001.4 — BLOCKING: план ещё недостаточен для проверяемого выполнения**

- **Source:** `experiment-plan.json:16–35`; `catboost_experiment.py:70–103`; protocol `:55–65`.
- **Command/result:** чтение source/plan. Preflight выдаёт общие counts, но не поддержку каждого fit/eval cohort по независимым группам. Нет реализованных `INSUFFICIENT_SUPPORT`/`UNSTABLE`, обработки numeric null, train-only preprocessing, full-cohort noGeo/baseline diagnostic и отчёта ошибок missing-geo. Bootstrap задан одной строкой без исполняемой реализации.
- **Minimum correction:** определить и реализовать построение всех cohorts, per-split rows/groups и exclusions; поведение при пустом train/eval и слабой поддержке; обработку null; baseline отдельно для ordinary/spatial train; обе paired разницы — geo-minus-noGeo и candidate-minus-baseline — с resampling целых групп. Проверить, что metadata/target не достигают model input и evaluation targets не влияют на fit/preprocessing/baseline. Ресурсные limits должны иметь конкретный способ исполнения и остановки, а не только JSON proposal.
- **Recheck:** синтетические fixtures с отсутствующей географией, null, пустой стратой, несколькими строками группы и изменёнными evaluation targets. Фактический fit/predict должен подтверждать одинаковые paired rows/groups и отсутствие leakage. Численные **quality/admission** gates могут оставаться OPEN до исследования; final holdout остаётся недоступным.

Минимальный следующий результат writer: законченный исполняемый offline experiment, полный dependency package, согласованные с поздним решением документы и синтетическое evidence. Затем fresh independent execution review точного snapshot. R7/R8 export runtime остаётся отдельно заблокированным до исправления ACL, независимого review и нового exact grant; этот review его не разрешает.

**Snapshot provenance**

HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`; working tree dirty; reviewed package untracked, поэтому Git HEAD не идентифицирует его содержимое. SHA-256 основных пяти файлов повторно проверены в конце review — без изменений:

| Файл | SHA-256 |
|---|---|
| `ml/p02/catboost_experiment.py` | `c37f32f5224f99de63942baa888a8164c1927260b51de53574d2de4453fb2030` |
| `ml/p02/experiment-plan.json` | `6169b6495fc21dd6cdf85efb975ed4922f057222904281327b3308ce6517a058` |
| `ml/p02/tests/test_catboost_experiment.py` | `3ab2b9880bb99bcd8629413e29f3b4ed72e7c30a78f872de8b4cda05c13d4c57` |
| `docs/evidence/p02/catboost-experiment/handoff.md` | `f1465bea0a2b0233da85b0a8bdbfb814a3db600eb96c3b8599ee692422e900ed` |
| `docs/evidence/p02/catboost-experiment/dependency-plan.md` | `8e576dcaf5b5390b38daa08b540a064c5872c0a399d0431780cd66290dc15d88` |
| `ml/p02/__init__.py` | `df9372841ce3b292321dc84264fe78e15af54cba5e205903f5f00585746dd954` |
| `ml/p02/tests/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| imported `scripts/p02_r8_research_export_r5.py` | `d6920dc30c9894d9875905c5b502b146ba2cd4a2a86e4b512fa3ba97f8dcfca3` |
