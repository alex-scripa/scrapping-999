# EV-005 correction handoff

Дата 2026-10-30, Europe/Bucharest. Writer: governance_fixer, Coordinator-assigned scope EV-005 + plan-only EV-001 + разрешённое owner workflow/handoff уточнение. **READY_FOR_RE-REVIEW**. Этот документ не закрывает finding и не является независимым verdict. Baseline остаётся BLOCKED; все 47 acceptance статусов сохранены.

Применены reviewer-corrections и smoke-verification. EV-005 независимо воспроизведён по NFR-001 Source/Acceptance, исходной assessment-таблице и owner U18/OWN-025: OPEN D01 относится к состоянию до U18, численный ceiling уже установлен. Исправлена только историческая квалификация Source; acceptance/evidence requirements и 200/min не менялись.

| Finding / authority | Correction | Check / evidence | Remaining |
|---|---|---|---|
| EV-005 | requirements.md: исторический OPEN до U18 | [actual checks](../evidence/ev005-2026-10-30/checks.json), reverse text/hash + governance --check | Fresh independent evidence_verifier; writer finding не закрывает |
| EV-001 | [reviewable smoke plan](../smoke-remediation-plan.md), без реализации/исполнения | Static source inspection, [read commands](../evidence/ev005-2026-10-30/read-commands.json); placeholder check отдельно в checks | MGOV-6 BLOCKED: отдельный preparation scope, safety review, local runtime permission, executed evidence и остальные mandatory gaps |
| Owner workflow 2026-10-30 | AGENTS.md: Coordinator/real agent_type, sequential writers, fresh fork_turns=none reviewers; manual fallback; PROJECT_STATE.md только append handoff | Reverse hash подтверждает единственную замену абзаца/append; policy copy unchanged | Coordinator создаёт независимый review после завершения writer |

## Snapshot boundaries / allowed delta

[Before snapshot](../evidence/ev005-2026-10-30/before-snapshot.json) снят **до изменений**: 355 non-ignored existing Git paths, digest `5e53c888906f149f410a25c9aa4d7789233fcc2951057c479703573447972d47`.

Старый [final snapshot](../evidence/migration-2026-10-30/final-snapshot.json) содержит 353 entries и исключает самого себя. Before manifest дополнительно содержит этот неизменённый final-snapshot.json и уже сохранённый Coordinator report-intake `docs/governance-reviews/evidence-review.md`; modified/deleted относительно старого final нет. Поэтому историческое утверждение reviewer о точном snapshot относится ко времени его проверки, до report-intake и этой correction. Старый final не переименован в current и не перезаписан.

Допустимы ровно 3 modified existing paths: `requirements.md`, `AGENTS.md`, `PROJECT_STATE.md`. Допустимые additions: `docs/smoke-remediation-plan.md`, этот handoff и 4 evidence файла `before-snapshot.json`, `after-snapshot.json`, `checks.json`, `read-commands.json` под `docs/evidence/ev005-2026-10-30/`. Удалений относительно before нет. [After snapshot](../evidence/ev005-2026-10-30/after-snapshot.json) содержит точные actual delta/hashes, исключает только себя; digest повторяется собственным алгоритмом, старый migration scope checker не ослаблялся.

Все старые input/final/writer-checks, owner sources/matrix, assessment/plan/review/history, evidence-review.md, acceptance, policy/kit/skills/roles и product paths сохраняются по before hashes. Existing dirty product changes были до writer и не присваиваются этому исправлению. Snapshot scope — non-ignored Git paths, без копирования .env/БД/ignored runtime artifacts.

## Actual checks / limitations

Команды, UTC, cwd, branch/HEAD, stdout/stderr и реальные exit codes сохранены в [checks.json](../evidence/ev005-2026-10-30/checks.json); безопасные read commands и pre-manifest command — в read-commands.json. Используется `D:/Miniconda3/python.exe -B`, PowerShell login=false.

| Actual command | Exit / наблюдение |
|---|---|
| `scripts/update_progress_artifacts.py --check` | 0; consistency: 47 requirements; это governance syntax/inventory check |
| `scripts/check_migration_scope.py` | 1; новые paths вне старого allowlist, historical final stale; report-intake editor links `/D:/...:line` не поддержаны старым relative-link checker. Первый повтор также фиксирует ещё не записанный after snapshot; итоговый повтор сохраняется отдельно |
| `scripts/smoke.py` | 2; NOT CONFIGURED, backend/БД не запускались |
| Inline read-only correction assertions из checks.json | 0; ровно 3 modified paths, 352 остальных before paths неизменны, включая 204 product files, acceptance/owner/assessment/reviewer evidence; 47 IDs и policy copy сохранены |

`scripts/check_migration_scope.py` проверяет старый Session C allowlist/final. Новые independent report/correction paths закономерно вызывают nonzero и stale final; это сохраняется как failure, а не скрывается или исправляется через --write-manifest. Editor links сохранённого reviewer report не переписывались: их проверка старым скриптом не даёт корректного локального path-resolution. Одноразовая read-only Python-проверка из checks.json проверяет новый точный allowed delta и сохранность прежних файлов; она не принимает миграцию или продукт. Временный evidence script, использованный для подготовки этой команды, удалён до final snapshot; отдельный validator не добавлялся.

`--write-summary`, `--write-manifest`, installers/apply, backend/БД/Docker/build/test suites/network/live source/training/deploy не выполнялись. Portable smoke.py только fail-closed placeholder; exit 2 / NOT CONFIGURED не PASS. Нет commit/merge/push/hooks changes. EV-002…004 не исправлялись; статусы требований не повышались.

Следующий шаг: Coordinator передаёт exact after snapshot новому evidence_verifier через real agent_type, fork_turns=none; reviewer читает repo sources и возвращает собственный verdict. При новых findings отдельный writer; иначе fresh migration_reviewer. Обязательные smoke/owner/migration gates сохраняются. **READY_FOR_RE-REVIEW**.
