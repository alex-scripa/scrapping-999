Independent evidence verdict: **VERIFIED for the reported exploratory comparison. No material blocker found within this scope.** This does not establish formal P-02 completion, product acceptance, physical independence, market-wide accuracy or deployment readiness.

Reviewed revision: `623f3d494d864e529a3f032c93646ecfe3ef37e5`. Worktree is dirty; study scripts and reports are untracked. HEAD alone therefore does not identify the reviewed study. Exact byte pins are below. No files were edited.

Checks and actual outcomes:

- `git rev-parse HEAD`, `git status --short`, source/report reads and targeted requirement searches: **exit 0**. An initial login shell emitted a PowerShell profile/Conda initialization error; subsequent commands used `login=false`.
- Read-only Python audit through `.tmp-p02-catboost-venv/Scripts/python.exe -B -`: **exit 0**, ending `ALL_ASSERTIONS_PASS; no evaluate, fit, DB or network calls`.
- Independently recomputed overall and price-segment metrics from saved predictions, using explicit NumPy formulas rather than importing the runner’s metric function.
- Independently reproduced the paired bootstrap with 2,000 draws, seed `20261108`, sorted pseudonymous groups and percentile endpoints.
- Recomputed per-row improvement counts and all leave-one-out mean improvements.
- Loaded each pinned frozen model and predicted the existing 15 screened rows in manifest feature order. **Both models reproduced every saved prediction exactly; maximum absolute difference was 0.0 EUR.** No fitting or evaluation-runner invocation occurred.
- Parsed the eight inspected Python sources with `ast.parse`. SQL was inspected statically.
- Final `Get-FileHash` inspection of all seven study artifacts: **exit 0**, unchanged hashes.

Audit-command disclosure: the first Python audit exited **1 / ERROR** because my syntax-check loop mistakenly passed the SQL file to Python’s parser. This was an audit-script error, not a study failure. The corrected command checked `.py` files only and completed successfully.

Verified numerical results:

| Metric | Without geography | With geography |
|---|---:|---:|
| Rows | 15 | 15 |
| MAE, EUR | 53,260.98435233844 | 18,450.10070109298 |
| Median APE | 37.17501773563677% | 28.3770981849689% |
| WAPE | 45.10584718185843% | 15.62508528209094% |
| Mean signed error, EUR | −11,097.06566086612 | −908.7447653208212 |
| Within ±5% | 0/15 | 4/15 |

MAE improvement is **34,810.88365124546 EUR / 65.35906925970487%**. The reproduced descriptive interval is **[10,547.341688153738; 74,298.13314823806] EUR**.

Geography has smaller absolute error on **13 rows**, larger error on **two**. Leave-one-out improvements range from **18,265.037394488707** to **38,413.51984088023 EUR**, supporting the report’s limited statement that removal of any single observation preserves the improvement’s sign.

For the **12 rows below EUR 180,000**, MAE is **29,718.784957971915 → 14,611.369876898469 EUR** and median APE is **48.961353598278684% → 31.786916897477845%**. For the **three expensive rows**, MAE is **147,429.78192980457 → 33,805.02399787104 EUR**. Reported rounding is accurate.

Verified artifact consistency:

- Counts reconcile: **1,863 − 671 − 1,133 = 59; 59 − 44 = 15**.
- The 1,133 technical/archive exclusions reproduce the report’s category totals.
- Screened and predicted pseudonyms have identical membership and order; all 15 are unique.
- Saved targets agree between both CSVs; prediction and target values are finite.
- Retained pseudonyms exactly match `screened_in` reconciliation cases.
- Observation dates range from **2026-11-10 through 2026-11-15**.
- Selection, reconciliation, evaluation marker, results and sensitivity hash references agree.
- Reference coverage matches the report: **56,893/62,207**, **222,469/269,059**, **38,186/41,640**.

Code/report correspondence:

The SQL selects the latest persisted snapshot inside the closed window using timestamp and ID ordering, within a read-only repeatable-read transaction ending in `ROLLBACK`. It includes row ceilings and a statement timeout. The preparation code applies consumed-capture exclusions before reconciliation and screens against archived cards, archived observations, live prior observations and current candidates. Selection contains no prediction or error ranking.

The evaluation code loads frozen models, exponentiates log-price predictions, checks saved-input/model hashes and exclusively creates the evaluation marker before inference. Existing `write_json` uses mode `"x"`, so a normal replay encounters the existing marker before model prediction. This was established by inspection; I did not invoke the evaluator or attempt another marker write.

The report appropriately distinguishes asking prices from transaction prices, automated screening from identity approval, and descriptive bootstrap results from calibrated confidence. Its conclusion—geography helped on this particular screened sample and remains a research candidate—is supported.

**EV-001.INPUT.1 — UNVERIFIED, retained limitation:** Original SQL projection bytes and raw per-row matching evidence are absent. The reported source fingerprint `872d6daa3b50b3e95d2364875916225580ba46efbd3d46bf692bcda4f10113bc` cannot reconstruct the extraction. Exact source timestamps, the broader 3,349-row inventory and original matching outcomes were not independently replayed. Date-only sanitized CSV rows do not prove post-cutoff timing or absence of physical overlap. The report explicitly discloses this; it is not a blocker to the authorized exploratory interpretation.

**EV-001.RESULT.1 — UNVERIFIED historical execution provenance:** Existing marker bytes and exclusive-create code support current replay refusal, but do not independently prove that inference historically occurred exactly once, that no prior holdout was opened, or that no other system activity occurred. The reported historical evaluation-command exit 0 was not witnessed by this reviewer. Current model readback and independently reproduced metrics verify the saved numerical result without establishing those broader historical negatives. This is an evidence limit, not a numerical failure or an exploratory blocker.

Exact SHA-256 pins:

| Artifact | SHA-256 |
|---|---|
| `screened.csv` | `78eebf0c4183c40f9d3e490caece84d41c0bed93ddf3b8f8181b75e250c90c82` |
| `selection.json` | `17e3a2b5aada36e4769d9edbe98dbb4c706cff757074a3ec8d4dfe2e0b006445` |
| `reconciliation.json` | `8b762e7bf6ccecb71d4349a5139bcd4cbebfaa619ed8b7b750977a7f33aab7b0` |
| `evaluation_started.json` | `840ca37ea2aaae9c5e08cc9628ba14100ef85d8fa30fa46086d93bc3209b48b5` |
| `predictions.csv` | `a61c81c8ec6f47b22df5f54ef4034c05cfb8e1ea3c571daf2b08b2993583aada` |
| `results.json` | `b482ad28245dbb165c4201c03f69c2855b36e95c4ecf6e4982963ed9ca593940` |
| `sensitivity.json` | `474be5f8471ed51389744e6882de3621731034df9f3847fd473f37a950095934` |
| Frozen manifest | `b6dc6fe37b0db67263174213cdd9077d94b68b5e7db6a9de090bc02aa475fe1b` |
| Geography model | `ac1b57b7eb50498638216ec760493676903c7c319fc6687951f74d495a2b164b` |
| No-geography model | `e65258f3ff14bd6d4395239e4500e608288bbb1a86238183d1f4da63f1587807` |
| Study runner | `aa820836c3a5743d99053c51d4aa97efe3114ea4c2b9e8a3ddd42f07dc649c9c` |
| Projection SQL | `5b808507bd85d32043b4685244e574ce93a7362512216782757d1d8f38503f35` |
| Reviewed result report | `28f4fea0ab67be731475c849797e3c8c883f2c770c9074869e841b5e748a4e9e` |
| Reviewed input review | `3ba622b5991285e717f0253144a5cac431a20a4f8275d55eee28f6d9d0588b63` |

Inspected dependency pins:

```text
p02_evaluate_frozen_geography.py 16e49598a03892812c188cbf9f1c436d1e2470c086f669ca60f498a0520bb597
p02_lightweight_comparables.py   1b25dab9f0e5a09ece121480aed78a9a6c1634437baa1dfff5c1a3f325599c0c
p02_reconcile_pilot_preview.py   a9966052dcda223ebf652154a6c7f3766cb516fbeee88cc8b74651890f962cfe
p02_review_pilot_cards.py        654c995b6d741d3cf559e6a675a9f4515b4bc12383e3c492007ff84b3c914626
p02_audit_pilot_identity.py      c92393184eb8ad6ed900f1b216e106b0257cfa183eff22de6d9250398d96109b
p02_lightweight_experiment.py    51978f138393ad3fcee226b67b0fd28d5b9ad1e61aa54c6fe4f35aae54050bef
p02_r8_research_export_r6.py     8aa39ceba2695ac0763ebaef1a5b474676266d903e370665e436cf701ddd9f27
```

A compact reproduction of the verified numerical checks, run from the repository root:

```powershell
@'
import csv, json
from pathlib import Path
import numpy as np
from catboost import CatBoostRegressor

p = Path("runtime/exports/p02-closed-pilot-20261117")
m = Path("runtime/exports/p02-geography-candidate-r1")
rows = list(csv.DictReader((p/"screened.csv").open(newline="")))
saved = list(csv.DictReader((p/"predictions.csv").open(newline="")))
y = np.array([float(r["target_eur"]) for r in saved])
b = np.array([float(r["without_geography_eur"]) for r in saved])
g = np.array([float(r["with_geography_eur"]) for r in saved])

for name, v in [("without_geography", b), ("with_geography", g)]:
    for mask in [np.ones(len(y), dtype=bool), y < 180000, y >= 180000]:
        yy, vv = y[mask], v[mask]
        e = np.abs(vv-yy)
        print(name, len(yy), e.mean(), np.median(e/yy)*100,
              e.sum()/yy.sum()*100, (vv-yy).mean(),
              int((e/yy <= .05).sum()))

d = np.abs(b-y)-np.abs(g-y)
order = np.argsort([r["group_key"] for r in rows])
rng = np.random.default_rng(20261108)
draws = [d[order][rng.integers(0, len(d), len(d))].mean()
         for _ in range(2000)]
loo = (d.sum()-d)/(len(d)-1)
print(d.mean(), np.percentile(draws, [2.5, 97.5]),
      (d > 0).sum(), (d < 0).sum(), loo.min(), loo.max())

manifest = json.loads((m/"manifest.json").read_text())
for name, spec in manifest["artifacts"].items():
    model = CatBoostRegressor()
    model.load_model(str(m/spec["file"]))
    x = np.array([[float(r[k]) if r[k] else np.nan
                   for k in spec["feature_order"]] for r in rows])
    actual = np.exp(model.predict(x, thread_count=2))
    expected = b if name == "without_geography" else g
    assert np.array_equal(actual, expected)
    print(name, "max_abs_difference_eur", np.max(np.abs(actual-expected)))
'@ | .tmp-p02-catboost-venv/Scripts/python.exe -B -
```

DB queries, network, training, new selection, evaluator execution, backend smoke and product acceptance tests: **NOT RUN**. Governance artifact generation was **NOT RUN** because this review was read-only. No acceptance status was assigned or changed.
