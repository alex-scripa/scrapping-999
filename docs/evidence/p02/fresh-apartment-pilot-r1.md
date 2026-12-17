# P-02 short fresh evaluation and closed calculator

## Collection window

Read-only API inventory on 2026-11-13 at 22:54 Bucharest time returned backend health UP, 1,290 active apartment sales first seen in the pilot window, 1,284 in the direct EUR price range and 1,235 with area and rooms in range. Of the last group, 140 had asking prices of at least EUR 180,000. The latest Discovery finished successfully and added 13 queue entries. Detail processing was running with 1,122 attempts, 1,020 completed cards, 101 not-found responses and zero failures. There were 877 actionable queue entries. These counters may change while processing continues. A request to regenerate the November 13 identity bundle from a read-only PostgreSQL projection was rejected by automatic approval review, citing the disposable-snapshot requirement. The updated identity reconciliation was not run.

The owner starts the project once per day. Use the regular scheduler as the primary source when the stack is healthy. For each daily session, check that discovery and detail processing actually complete before shutdown. The scheduler's cron ticks require a running backend. Pending signals already written to PostgreSQL survive restarts. Ticks that occur while the backend is off are not recorded. The file-only collector below is a fallback.

On 2026-11-08 the local `docker compose ps -a` showed PostgreSQL exited with code 255 and the backend restarting. The backend log showed Flyway could not connect to the database. The inspected backend log window contained no dispatch markers for either discovery or detail refresh. The PostgreSQL exit cause and prior successful job history were not established. This was a read-only check.

After the owner started the project, a read-only check at 23:06 Bucharest time on 2026-11-08 found PostgreSQL healthy and backend health `UP`. The latest Discovery ended at 23:03 with `SUCCESS`, two finished segments, 6,639 unique source IDs and 13 new queue entries across the configured catalogue segments. The current detail run had attempted 405 cards, completed 372 and received 33 not-found responses, with zero failures or retries. It was still `RUNNING`, and one scheduled detail signal was pending. The API also showed an earlier successful scheduled Discovery and completed detail runs. These counts are for collection operations. Eligibility for the apartment-sale evaluation requires a separate filtered export and reconciliation.

The pilot uses the week from 2026-11-09 00:00 inclusive to 2026-11-16 00:00 exclusive, Europe/Bucharest. The proposed evaluation date is 2026-11-16 after reconciliation and review. The seven-day window is a project choice and does not depend on the observed model errors. Use all eligible groups available in the window. If support is small, report the result as preliminary. Report the number of distinct groups overall and in the EUR 180,000 and above band. No minimum support for product acceptance is set here.

On 2026-11-10 at 18:36 Bucharest time, Compose reported PostgreSQL healthy and the backend health endpoint returned `UP`. The 18:30 Discovery finished successfully with 6,739 unique IDs and 16 queue additions. The 18:35 detail run finished successfully with all 16 cards completed and zero failures or not-found responses. The jobs overview reported no active jobs and zero actionable or scheduled work. Read-only listing pagination reached the pilot cutoff after seven pages. The API exposed 666 active apartment-sale listings first seen in the window, 664 within the direct EUR price filter, and 649 after the area and room filters. Of those 649, 67 were at or above EUR 180,000. This count does not establish geographical eligibility, object novelty, or a clean evaluation export.

## Scheduler preview on 2026-11-10

The live metadata check found `property_object_listing_link`. The running database lacks `property_listing_version`, `property_listing_review_event` and `reuse_review_pending`. The preview cannot treat a candidate as an approved new object from this schema.

The [projection](../../../scripts/p02_pilot_readonly_candidates.sql) selects active apartment sales first seen in the pilot window under a read-only transaction with a 12-second statement timeout and a 5,000-row accepted ceiling. The [preview runner](../../../scripts/p02_reconcile_pilot_preview.py) compares against the pinned November 4 archive. It checks exact source IDs, links to prior listings, normalized buildings and coordinates rounded to four decimal places. It excludes ambiguous repeated keys in the current batch. These are conservative matching signals. A building or coordinate match alone does not establish that two listings represent the same unit. Raw identifiers, addresses and exact coordinates were processed in memory and omitted from the CSV.

| First exclusion reason | Rows |
|---|---:|
| Possible prior building or coordinate match | 573 |
| Missing or out-of-range geography | 47 |
| Ambiguous current group | 6 |
| Price currency inconsistent with direct EUR | 1 |
| Remaining pending identity review | 41 |

The projection contained 668 rows at the later read. Four of the 41 pending rows were at or above EUR 180,000. The preview contains zero evaluation-approved rows. Its one-time pseudonyms are local to this output. A reviewed final export will require source-side reconciliation and its own manifest. No test metrics were calculated.

Output is in `runtime/exports/p02-scheduler-preview-20261110/`. Preview SHA-256 is `6625de5e871278e661cc78a815443af3a48c1bd987fac56e4eea661f145e9217`. The command and follow-up audit exited 0. The audit verified the exact CSV columns, row counts, unique pseudonyms, digest and rejection of prior IDs, prior object links, historical blockers and current-batch ambiguity.

```powershell
$rows = Get-Content -Raw scripts/p02_pilot_readonly_candidates.sql | docker compose exec -T postgres sh -c 'psql -X -qAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$rows | D:/Miniconda3/python.exe -X utf8 -B scripts/p02_reconcile_pilot_preview.py --backup runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump --pg-restore "C:/Program Files/PostgreSQL/17/bin/pg_restore.exe" --output runtime/exports/p02-scheduler-preview-20261110
```

The [second-pass audit](../../../scripts/p02_audit_pilot_identity.py) used the same read-only projection and screened the 41 pending rows against both the archive and the current batch. It flags different IDs within 50 metres with area within the R6 tolerance, and requires rooms and floor to agree when both are known. Eight candidates had an archive signal only, four had both archive and current-batch signals, and 29 had no nearby signal. The archive had usable coordinates and area for 56,893 of 62,207 apartment rows. This coverage and the limited attributes leave missed duplicates possible. All candidates still require a source-side identity decision. The audit saves only aggregate counts. Its boundary test covered a match across neighboring spatial buckets and rejections for same ID, excess distance and incompatible attributes.

The [card review](../../../scripts/p02_review_pilot_cards.py) compared all 41 pending candidates against the current batch, 62,207 archived apartment cards, and 269,059 archived observations for those cards. Of the historical observations, 222,469 had usable area and location or building evidence. The scan considers the same normalized building or a distance of up to 150 metres with compatible area. It records agreement, missing fields, or contradictions for building, rooms, floor, layout, building type and building floor count. Price plays no role in matching. The [read-only projection](../../../scripts/p02_pilot_card_review.sql) supplies the additional card fields.

Eight cases had at least one compatible match, 23 had only pairs with a known conflicting field, and 10 had no screening match. The history did not add a compatible match for any case that lacked one in the archived card view. The per-case report under `runtime/exports/p02-scheduler-preview-20261110/card-review.json` contains only ordinals, counts, distances and attribute relationships. Contradictions in the observed pairs do not establish that a case is a new physical apartment. All 41 remain pending, with zero rows approved for model evaluation. The projection and local review exited 0. The check covered duplicate reference suppression, COPY JSON decoding, matching attributes and layout conflicts.

## Linked review bundle and final export

On November 14 the owner explicitly requested extraction of the fresh candidates. The bounded read-only projection returned 1,555 rows. The original archive filters left 76 candidates, of which 31 were first seen at or before the consumed November 10 capture and were excluded. The remaining 45 contain 12 with no screening match, 28 with only conflicting pairs and five with a compatible possible match. The latter five are omitted from `runtime/exports/p02-pilot-review-bundle-20261114/screened-pending.csv`, leaving 40 pending rows, including six at EUR 180,000 or higher. The CSV SHA-256 is `44449618ebfc12c020667731ca4225233ed1f33916bb3441954e5877b05384de`. All 45 case keys and CSV hashes were checked. This is an unapproved pre-cutoff preview. First-seen exclusion does not resolve reposts with new source IDs. No prediction or accuracy calculation was performed on these rows.

The current [bundle runner](../../../scripts/p02_review_pilot_cards.py) creates a CSV, card evidence and a decisions template from one PostgreSQL read-only snapshot. Use `psql -v pilot_bundle=1` with the card projection and `--bundle` with the runner. The database transaction provides the capture timestamp. All three records link cases using the same one-time pseudonyms. The bundle manifest pins the exact projection, CSV and card evidence. Source identifiers stay in memory.

The November 10 preview bundle is under `runtime/exports/p02-pilot-review-bundle-20261110/`. It screened 671 source rows and has 41 pending cases. Counts remain 8 possible matches, 23 with only conflicting pairs and 10 without a screening match. There are zero approved rows.

Capture a new bundle at the cutoff before another refresh replaces the current observation fields. The running schema cannot reconstruct every prior version after such a replacement. Review decisions must come from the source-side identity comparison for that exact capture. The sanitized bundle and its hash alone do not demonstrate physical identity. In the reviewed copy of the decisions template, use `APPROVE` with `DISTINCT_IDENTITY_REVIEWED`, or `EXCLUDE` with `PRIOR_OR_POSSIBLE_DUPLICATE` or `INSUFFICIENT_IDENTITY_EVIDENCE`. An open or missing decision stops export. Cases flagged as possible matches are excluded from this pilot.

```powershell
D:/Miniconda3/python.exe -B scripts/p02_finalize_pilot_export.py --bundle <post-cutoff-bundle> --decisions <reviewed-decisions.json> --reviewed-decisions-sha <reviewed-sha256> --output <final-output-directory>
```

The finalizer refuses a pre-cutoff bundle or modified inputs. It produces a sanitized CSV, reconciliation report and manifest for the separate evaluator. A synthetic end-to-end check covered successful assembly, hash binding, and rejection before cutoff, on open decisions and on an approved possible match. No final real export or model evaluation was run.

## Source eligibility

Use the public [999 apartment catalogue](https://999.md/ru/list/real-estate/apartments-and-rooms) and verify the sale type, direct EUR asking price and required fields on each included source observation. The unfiltered catalogue includes rent. Capture first observed time within the window and review cross-snapshot identity before including a row. Exclude known prior objects and unresolved matches. Familiar geographic cells are eligible for this main test. The separate cold-area test is outside this short pilot.

Keep collection separate from the application database. The source-side reconciliation may use the listing identity and normalized object evidence under controlled access. Export only the pseudonymous group key, observation date, price and approved model features. No descriptions, contact details, photos or source identifiers enter the evaluation CSV. Record exclusion counts, then pin the CSV, manifest and reconciliation report for review. The [existing evaluator](frozen-geography-candidates-r1.md#evaluator) runs both frozen models once after that review. A small or inconclusive result does not trigger a second evaluation on the same groups.

Source feasibility was checked on the public catalogue and [robots instructions](https://999.md/robots.txt). The application collector persists through the backend. This pilot has a separate file-only collector.

## File-only collection

Run this command inside the collection window. It checks the robots instructions, reads the first catalogue page, and fetches at most 15 detail pages by default, with a two-second pause between requests. The hard limit is 30 detail pages per invocation. Redirects and retry loops are disabled. HTTP 403, HTTP 429 and other unexpected detail transport or content errors stop the batch. The first page is a bounded convenience sample and does not represent full market coverage.

```powershell
D:/Miniconda3/python.exe -B scripts/p02_collect_fresh_apartments.py --backup runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump --pg-restore "C:/Program Files/PostgreSQL/17/bin/pg_restore.exe" --limit 15
```

The script reads the pinned backup offline to exclude exact prior apartment listing IDs. It also skips IDs already staged in this workspace. Each invocation writes a separate batch under the Git-ignored `runtime/exports/p02-fresh-pilot-intake/` directory. Only the source listing ID, observation timestamp, approved numeric fields and reconciliation status are staged. The source ID is local reconciliation metadata and must be omitted from the sanitized evaluation CSV. A new listing ID can still correspond to an earlier property. Every collected row stays `PENDING` until that comparison is reviewed.

Offline checks passed on both repository HTML fixtures. They verified explicit sale and EUR filtering, known and staged ID exclusions, a controlled HTTP 429 stop, robots denial before the page request, and collection-window refusal. The offline backup scan found 62,207 prior apartment listing IDs. The actual CLI refused the pre-window invocation with exit 2. Live HTTP collection, recurring scheduling and cross-snapshot object reconciliation remain pending.

## Local calculator

`scripts/p02_apartment_calculator.py` loads the pinned geographic CatBoost model and counts distinct development groups in the selected 0.02-degree cell. Inputs are area, room count, latitude and longitude, with optional floor and building floor count. The prototype returns EUR and can convert to MDL at a user-supplied rate. The confidence label is conservatively low pending fresh evaluation. The displayed fixed ±5% range is an interface reference. It has no measured coverage.

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -X utf8 -B scripts/p02_apartment_calculator.py --area 62 --rooms 2 --latitude 47.02 --longitude 28.84 --floor 4 --building-floors 9
```

Two local sample inputs passed with the pinned model. The example above returned 123,891 EUR and 95 development groups in its cell. An input in an uncovered cell returned low confidence with zero groups and accepted an explicitly provided exchange rate. A floor above the building height exited 2. These checks exercise the interface and model artifact. They do not measure forecast error.
