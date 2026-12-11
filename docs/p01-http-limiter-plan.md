# P-01: shared HTTP request budget, retry and anti-bot stop

Status: VERIFIED_SCOPED_PACKAGE / PASS, 2026-11-03. Independent result review: [review 2](governance-reviews/p01-http-limiter-result-review-2.md). Decision: IN_SCOPE. Requirements: NFR-001, OWN-025; SC-004. Authority: approved P-01 scope/execution, owner decision U18 ceiling 200 requests/min, and the residual gate audit [crosswalk](evidence/p01-remaining-gate-audit-2026-11-03/requirements-crosswalk.md). No new request ceiling, retry count, or timing SLA is introduced by this package.

## Goal

Verify the shared HTTP budget applies across discovery/detail/BNM clients and their retries; prove at most the configured number of attempts; verify delta/date `Retry-After`; and verify known anti-bot responses stop immediately without retry. Fix only defects demonstrated by focused tests. The current configuration resolves the owner's 200/min limit to an effective 300 ms minimum interval; retain any stricter configured minimum.

## Scope and deliverables

- Trace all production external HTTP paths through the single `CatalogHttpClient` / `GlobalRequestLimiter` beans; record which clients share the limiter.
- Focused deterministic tests for the 200/min effective interval, stricter minimum interval, aggregate request scheduling across shared consumers, bounded retries, retry-attempt metrics, `Retry-After` seconds and HTTP-date handling, and anti-bot stop behavior.
- Test interrupted limiter acquisition and concurrency invariants. If it reproduces permit over-release, fix the lifecycle minimally and add a regression test.
- Store exact offline command/output, source change list and frozen input manifest under `docs/evidence/p01-http-limiter-2026-11-03/`; preserve existing artifacts.
- A new independent milestone review checks the frozen source and test result. Acceptance is not promoted by this package.

## Safety and non-goals

Use only in-memory/mock HTTP client requests and focused Java unit tests. No sockets/listeners, HTTP source access, 999/BNM requests, backend application, database, Docker, migration, training, dependency installation, deployment, or rate-limit policy changes. Maven must run offline with the exact selected test classes; do not run the full suite. If the test method requires a network listener or a runtime environment, stop and revise the test approach before executing it.

## Package gate

The selected checks must prove the aggregate limiter is shared, 200/min is not exceeded through retries, retry attempts remain bounded, supplied `Retry-After` is respected, anti-bot responses do not retry, and interruption cannot increase effective concurrency. Preserve any failure and do not describe configuration/code existence as evidence. NFR-001, OWN-025, REQ-004 and P-01 remain unaccepted unless a later complete milestone review says otherwise.


