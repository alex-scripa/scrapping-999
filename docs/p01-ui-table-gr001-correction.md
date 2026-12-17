# P-01 UI tables — GR-001 correction fixture

**Status: READY_FOR_RE-REVIEW; corrected source not rerun.** This is a narrow correction after the independent UI-table review, [GR-001](governance-reviews/p01-ui-tables-result-review.md). The first safety review rejected runtime authorization with EV-001 because the fixture also called the map overview API; that report is preserved at [p01-ui-table-gr001-safety-review.md](governance-reviews/p01-ui-table-gr001-safety-review.md). The map overview call was removed. The first corrected run failed because PostgreSQL JDBC could not infer `Instant` bind types ([preserved run](evidence/smoke-20261103T192148Z-034367f5/)); timestamp arguments now use `Timestamp.from(Instant)`. The second run then found the required `scraping_run.catalog_segment` missing ([preserved run](evidence/smoke-20261103T192509Z-b3d49a54/)); the synthetic insert now explicitly supplies `FIXTURE`, matching the existing cleanup smoke test. The third run reached assertions but used JSON key `title` for the observation response, which returns the SQL column `preview_title` ([preserved run](evidence/smoke-20261103T192816Z-50c19eea/)); the assertion helper now takes an explicit title JSON key per endpoint. All three failures remain preserved. The current exact source has not been compiled or run.

## Scope

Requirement mapping: NFR-004 / SC-005, limited to the four server-paginated table endpoints identified in the independent review: listings, map-cell listings, discovery observations, and admin pending reuse reviews. Test-only synthetic rows are created in a separate `tables` database inside the existing disposable fixture runner. No product behavior, schema, API, acceptance, or P-01 status changes are proposed.

The new test starts a distinct `FixtureSmokeSupport("tables")` context and database rather than adding query work to the existing ingestion method. It exercises each real GET API with five synthetic rows, size two, pages 0–2; checks default sort behavior, asc/desc across page boundaries, explicit null-last order in both directions, deterministic equal-key tie order, out-of-range page emptiness, and invalid sort HTTP 400. The fixture uses a new exact database identity (`fixture_<run-token>_tables`) with the existing pre-refresh sentinel, network-none runner, shared private runner/PG namespace, tmpfs-only PG data, suppressed schedulers/startup runners, strict loopback-only HTTPS transport, and owner-labelled teardown. The existing 300-second overall, 120-second readiness/context, 30-second test-body and 30-second teardown limits are unchanged.

## Offline preparation checks

The package source pins are in [`fixture-contract.json`](../scripts/smoke/fixture-contract.json); the current SHA-256 is `f8b95a2f52b4a88cff6002e329d375c648c0860245ae3d3e9526bd801ec42be0` and the pinned-input tree SHA-256 is `c15e45c7cd6d16f576ad16ccde73eb23ad9d2fa133ef9fb735086849213c6721`. The contract contains 205 exact source/fixture/cache inputs and requires three selected smoke tests, including the new dedicated pagination test. Offline preflight reports `READY_FOR_SAFETY_REVIEW`, with no missing or changed inputs. The Python harness guard suite passes 13/13. The test calls only the four table endpoints in scope.

For the current corrected source snapshot, no Docker, backend application, database, TLS listener, network, live source, dependency install, migration, deployment, model training, or data mutation was performed. The prior snapshot did execute and fail; its saved JUnit report attributes the failure to JDBC `Instant` type inference, and teardown errors are empty. The Java source containing the `Timestamp.from(Instant)` fix has **not** been compiled or executed. A fresh independent review of this exact updated contract/source is required before any new runtime grant is considered.

## Independent safety review request

Review the exact current `scripts/smoke/fixture-contract.json` SHA-256 and all pinned inputs; inspect the new test, case-name guards, runner's third database/suite changes, selected JUnit command, resource/time limits, and all cleanup paths. Confirm the only database reachable is the fresh run-token-bound `tables` database on the runner's disposable PostgreSQL instance, that the workload stays in the 30-second method and 300-second global budgets, and that no live/source/outside-network/working-DB path exists. Return APPROVE/REJECT with exact contract SHA and any conditions. Approval for preparation alone is not runtime authorization; Coordinator must issue a matching exact grant after an APPROVE.

Exact future command if independently approved and then explicitly granted by Coordinator:

```powershell
D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/p01-ui-table-gr001-execution-grant.json
```

No execution grant is present in this package. GR-001 remains OPEN until dynamic results and a fresh result review; NFR-004 and P-01 remain unaccepted/in progress.
