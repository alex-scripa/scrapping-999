# Independent milestone review — P-01 UI tables package

Review date: 2026-11-03
Reviewer: independent milestone reviewer
Scope: frozen UI tables package only; no product files edited.

## Snapshot and provenance

- Source: `docs/evidence/p01-ui-tables-2026-11-03/frozen-snapshot.json`.
- Recheck command: `D:/Miniconda3/python.exe -B -c "... git ls-files -co --exclude-standard ... SHA256 ..."` (inline manifest recomputation; excludes only the manifest itself).
- Result: 901 files; tree SHA256 `4a5141f9d355bde2666dbcbd57e5858d22e665740fc23657fe876647e89c58ab`; matches the frozen manifest exactly. Manifest HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, branch `master`.
- Workspace is broadly dirty from prior work. Review scope was limited to the frozen P-01 UI package; presence of unrelated changes was not treated as this package's evidence.

## Goal, requirement, and milestone boundary

- `PROJECT_GOALS.md` SC-005 calls for a complete table inventory and checks of default sort/direction, server behavior, NULL handling, and keyboard controls.
- `requirements.md` NFR-004 defines the table contract: explicit natural default and direction; sorting meaningful columns; server allowlist for paginated server data; NULL last both directions; keyboard/ARIA. It is DERIVED, not owner-authored primary scope.
- `implementation-plan.md` P-01 includes these table checks in the wider stabilization milestone. `docs/p01-ui-tables-plan.md` scopes this controlled package and explicitly says this is not the full P-01 gate or acceptance. It calls for pagination behavior coverage and says to leave checks OPEN when the environment cannot safely prove them.
- `docs/acceptance.md` leaves NFR-004 `Неподтверждено`; `PROJECT_STATE.md` leaves P-01 `IN_PROGRESS`. This review does not promote either.

## Inventory and source review

- Command: `rg -n '<table' frontend/src --glob '*.vue'`.
- Result: exactly 14 native table elements, across Dashboard (2), Collection (5), Quality (1), EDA (2), Listing detail (1), Listings (1), Map (1), and Admin pending reviews (1). This agrees with the 14-row `table-inventory.md`; no current frontend `<table>` was omitted.
- Reviewed the table views, `SortableHeader.vue`, `sortableTable.ts`, related API call sites, and backend query code for Listings, Map cell listings, Discovery observations, and pending/history review rows.
- The source shows meaningful displayed data columns wired to sort keys for the inventoried tables; action-only columns are not sort keys. Defaults are explicit and visible, including the added Quality “Проблем всего” key. Local full-array sorting retains missing values last in both directions and JavaScript's stable sort preserves equal-key input order. Table headers use native buttons, active `aria-sort`, and visible arrows; CSS focus-visible outline is present. Browser artifact exercises keyboard focus and Enter activation.
- For the four actual server-page tables, source inspection shows explicit sort allowlists, SQL ordering before `LIMIT/OFFSET`, null-last clauses for nullable keys, and deterministic secondary keys. Frontend handlers send sort state to the endpoint and reset page to zero after changing sort. This is source/query evidence only. The package did not execute backend query tests or a disposable database pagination check; it therefore does not dynamically establish cross-page server ordering, NULL placement, or tie stability.

## Executed evidence

- Source: `docs/evidence/p01-ui-tables-2026-11-03/frontend-test.log`.
- Captured command/result: `node --test tests/*.test.mjs`; 3 passed, 0 failed/skipped. The tests cover local default reversal, switching column, NULL-last both ways, stable equal-value order, and rejection of unknown local sort keys.
- Source: `frontend-build.log`.
- Captured command/result: `vue-tsc -b && vite build`; TypeScript/build succeeded, 1860 modules transformed.
- Sources: `browser/browser-checks.json`, `browser/sortable-table-default.png`, `browser/sortable-table-keyboard.png`.
- Captured synthetic browser result: initial descending default and row order, Tab focus with visible 2px outline, Enter on another header selecting ascending, Enter on the default header reversing it. The fixture contains four synthetic rows and explicitly records no backend/API/999 access.
- Limitation explicitly recorded in the browser artifact: backend allowlists/SQL were inspected but backend pagination was not run.

## Findings

### GR-001 — Server-paginated sort behavior is not dynamically verified

- Source: `docs/p01-ui-tables-plan.md` verification section requires coverage of server sort page changes; `implementation-plan.md` P-01 verification calls for server sorting/pagination/NULL fixtures. `table-inventory.md` and `browser/browser-checks.json` state that only backend source was inspected and no backend/DB was started.
- Command/result: no backend query integration test or disposable database pagination command/result is present in this package's evidence directory. The frontend unit tests and synthetic browser fixture do not cross the API/database boundary.
- Assessment: source is consistent with allowlisted server ordering and LIMIT/OFFSET, but static inspection cannot demonstrate real page transition order, SQL NULL placement, or deterministic ties under actual query execution. This mandatory behavior check is NOT RUN; leave GR-001 OPEN.
- Recheck: run the required isolated fixture/query tests for each server-paginated table, record exact commands and results, and verify sort changes across page boundaries plus NULL/tie cases. Preserve the no-working-database/no-live-source boundary.

No other unsupported inventory or source findings were identified in this scoped review. Browser evidence is appropriately described as synthetic-only and does not overclaim backend execution.

## OPEN status and verdict

- NFR-004 remains `Неподтверждено`; P-01 remains `IN_PROGRESS`; this package review does not accept REQ-007, NFR-004, SC-005, or P-01.
- GR-001 remains OPEN pending dynamic isolated server-pagination/query evidence.
- Verdict: **FAIL** for the scoped package gate because a required server-pagination behavior check is NOT RUN, despite successful frontend unit/build/browser checks and consistent static query inspection.
