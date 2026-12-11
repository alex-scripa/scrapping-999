# P-01 UI tables package — writer handoff

**Status: READY_FOR_INDEPENDENT_REVIEW.** The package is scoped to the owner-authorized NFR-004 / SC-005 table inventory and sorting UX work in [plan](../p01-ui-tables-plan.md). The writer did not mark NFR-004, REQ-007, P-01, or any acceptance item PASS/COMPLETE.

## Findings and changes

- Audited all 14 native data tables found under `frontend/src` and their pagination/data sources: [table inventory](../evidence/p01-ui-tables-2026-11-03/table-inventory.md).
- Fixed first-click behavior so clicking the active default sort reverses the displayed direction in every local table and in the server-paginated Listings/Map handlers.
- Made the Quality table's pre-existing `issues DESC` default visible and sortable by adding its total-problems column.
- Made the Collection daily metrics `Контроль` data column sortable by the number of quality flags.
- No backend/API production code, DB/schema, retention, model, auth, deployment, or acceptance status was changed.

## Verification evidence

- `frontend-test.log`: `pnpm test`, exit 0, 3/3 passed (default-direction reversal, new-column ASC, NULL-last both directions, stable ties/unknown-key behavior).
- `frontend-build.log`: `pnpm build`, exit 0 (`vue-tsc -b && vite build`).
- `browser/browser-checks.json`: local Vite page with four synthetic rows only. Default DESC and active `aria-sort`, Tab reachability, 2px focus-visible outline, and Enter activation/order were observed. Screenshot: `browser/sortable-table-keyboard.png`.
- Server-page behavior is statically traced to API calls and explicit server SQL allowlists with `LIMIT/OFFSET`, `NULLS LAST` for nullable fields, stable ID/version ties, and page reset. No backend or DB was launched; dynamic server-pagination/SQL integration evidence is left OPEN for the broader P-01 gate.

## Frozen snapshot and independent review

`../evidence/p01-ui-tables-2026-11-03/frozen-snapshot.json` is the writer's exact non-ignored workspace file manifest, including SHA-256 per path and a stable tree digest. `make_snapshot.py` reproduces it (excluding only its output manifest from its own input list). The independent `milestone_reviewer` must verify the repository sources and this exact snapshot independently, then return findings/verdict. Coordinator should preserve that report verbatim.

No working backend/DB, live source, network dependency installation, account, migration, training, deployment, commit, or push was used.
