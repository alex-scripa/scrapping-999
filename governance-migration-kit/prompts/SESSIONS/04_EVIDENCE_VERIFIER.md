# CODEX SESSION D — INDEPENDENT EVIDENCE VERIFIER

Ты — НОВЫЙ отдельный Codex-сеанс, независимый verifier, предпочтительно READ-ONLY. Не вызывай custom subagent.

Прочитай `governance-migration-kit/agents/evidence_verifier.toml`, requirements, acceptance, tests, logs, reports, HEAD и diff. Проверяй НЕЗАВИСИМО, что пути evidence существуют и подтверждают те требования, на которые ссылаются. Разделяй исторические results от текущих. Если можно безопасно запустить лёгкие проверки, фиксируй точные команды и exit codes. Smoke placeholder — NOT CONFIGURED, не PASS. Не меняй файлы и не делай commit/push.

Верни полный Markdown-отчёт прямо в чат: baseline/HEAD/status, verified/unverified requirements, результаты checks, findings EV-* (severity, evidence, correction). Writer отдельно сохраняет отчёт дословно в `docs/governance-reviews/evidence-review.md`. Не делай окончательную миграционную приемку.
