**VERDICT: BLOCK** для frozen snapshot `385babb661f7124f80e196d4808a281e3c160f1d1aa6c57f539ccd680e354098`.

HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`; working tree dirty, пакет untracked. Проверены все **26 pins**, несовпадений нет. Файлы не изменялись.

Блокирующие findings:

- **EV-001 — ERROR: runtime metadata несовместимы с actual contract.** `scripts/p02_legacy_audit.py:208` читает `runtime["platform"]`, но контракт содержит `image_platform`. На actual contract с подменённым Docker metadata-вызовом воспроизведён `KeyError 'platform'` после первого mock-вызова. Grant уже будет consumed, а `execution-result.json` ещё не создаётся: `docker_metadata()` вызывается до `try/finally` на строке 453. Существующий тест скрывает ошибку отдельным fixture с ключом `platform`.

- **EV-002 — FAIL: descriptive strings попадают в машинные аргументы Docker.** Строки 262 и 267 передают значения actual contract буквально: `--memory-swap` получает `16g (equal to memory limit; no container swap allowance)`, а `size=` PGDATA получает `14g (hard mount size bound; …)`. Это не корректные значения размеров. Локальный вызов `create_args(actual_contract, …)` подтвердил оба аргумента; `tmpfs_size_bytes()` для сформированной PGDATA option вернул `None`. Unit test использует исправленные машинные значения `"16g"`/`"14g"` и этот дефект не обнаруживает.

- **EV-003 — FAIL: проверка mount identity логически невыполнима.** На строке 339 `expected_tmpfs_mounts` включает `/input/source.dump`, хотя этот destination обязан быть bind mount. Строка 347 требует его присутствия среди mounts типа `tmpfs`. Независимый mock с тремя корректными tmpfs и одним readonly archive bind воспроизвёл `AuditError: archive mount identity mismatch; refusing cleanup`. После исправления предыдущих ошибок корректно созданный контейнер всё равно не пройдёт проверку перед стартом.

- **EV-004 — FAIL: fail path создания контейнера не имеет receipt-bound recovery.** На строках 460–466 ID сохраняется только после успешного возврата `docker create`. Если daemon создал контейнер, но CLI завершился timeout/ошибкой или ответ потерян, `container_id` остаётся `None`; `finally` его не удаляет, `owned-resource.json` отсутствует. Единственный документированный cleanup требует этот receipt на строке 561. Нужен проверяемый способ восстановить точный ID только своего create-attempt и удалить его после полной проверки ownership, включая такой ambiguous failure.

- **EV-005 — FAIL: заявленные resource limits частично не обеспечены.** `max_elapsed_seconds=6000` и `persistent_profile_artifacts_max_bytes=524288` нигде не читаются runtime-кодом. `aggregate_output_max_bytes` проверяется только после полного захвата stdout через `subprocess.PIPE` на строках 192–193 и декодирования результата. Следовательно, 256 KiB — проверка уже полученного результата, а не предел capture. Требуются реальные ограничители либо исправленный контракт перед новым review.

Проверки, выполненные сейчас:

| Проверка | Exit | Наблюдение |
|---|---:|---|
| `git rev-parse HEAD`; `git status --short` | 0 | Revision выше; dirty worktree |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_legacy_audit -v` | 0 | 12 tests, `OK` |
| `D:/Miniconda3/python.exe -B scripts/p02_legacy_audit.py --preflight-only` | 0 | `READY_FOR_ISOLATION_REVIEW_ONLY`; runtime/container false |
| Read-only Python hash сверка checkpoint и всех pins | 0 | 26 pins, mismatches `[]` |
| In-memory mock probes actual contract, аргументов и mount inspection | 0 | Воспроизведены EV-001–003; отсутствует чтение двух лимитов из EV-005 |

Проверенные SHA-256:

- Runner: `a7e745562cce63de361730e2d653ab4217259971e1ffe4cf27bb80754f8c103a`
- SQL: `84d9fe2eebc7d318e06eb541e118ed5dc0b8c0dfd3a980d4bc9a8f108018bbeb`
- Contract: `e6af852daa658c02b8c758ea57220d9a41bd56964d5ef5e12fea5ac4eab34d02`
- Input: `77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc`, 524,134,159 bytes.

SQL независимо просмотрен против V4/V6/V11 и TOC: используемые столбцы и типы присутствуют в schema sources; sale/rental/object-link joins имеют PK по `listing_id`, поэтому ожидаемого размножения строк нет. Явного дефекта PostgreSQL grammar при чтении не обнаружено; полный grammar parse и исполнение — **NOT RUN**. SQL выводит агрегаты, фиксированные enum buckets и даты; raw identifiers/text в итоговый JSON не выбираются. Runtime privacy остаётся **UNVERIFIED**.

Статически заданы network none, Unix socket, отсутствие published ports, readonly archive bind, readonly rootfs, pinned image и локальный Docker endpoint. Cleanup ограничен exact ID, image и ownership labels; source container явно запрещён. Однако actual mount inspection сравнивает только basename archive source, а cleanup проверяет только immutable ownership — полный список isolation checks из contract cleanup section фактически не повторяется.

16 GiB cgroup учитывает tmpfs и память PostgreSQL совместно. PGDATA 14 GiB оставляет максимум 2 GiB для остальных tmpfs, PostgreSQL и служебной памяти; достижение mount limits одновременно может привести к OOM раньше заполнения PGDATA. `max_wal_size=1GB` не является жёсткой квотой WAL. При этом hard cgroup/tmpfs limits ограничивают рост; успешное размещение restore в этом бюджете **UNVERIFIED**. Фактическая возможность pinned image и entrypoint инициализироваться с указанными rootfs/tmpfs/capabilities также **UNVERIFIED**.

Grant template имеет `NOT_ISSUED`, runtime false. Код проверяет timestamps, hashes и использует exclusive consumption до Docker. Это не выданное разрешение. После исправлений необходимы новый frozen snapshot, новый независимый review и exact Coordinator grant.

Docker, контейнеры, PostgreSQL, restore/profile, migrations/backend и training: **NOT RUN**. Отсутствие V20/V21 не использовано как blocker. Acceptance и P02_COMPLETE этим review не решаются.
