# P-02 isolated exploratory CatBoost search R1

The owner requested a bounded search and disjoint evaluation. This run uses legacy apartment-sale asking prices under the exploratory scope of SC-007 and TECH-01/02/05. It uses the same sanitized fields and source archive as the lightweight experiments. The backup was read offline and no database server was used.

The first 3,500 extracted records matched the R1 dataset field by field before assignment of test groups. All groups represented in that prefix were excluded from both tests. The two tests also have no group overlap with each other or with development. All 59 cold cells are absent from development and the other test. Geographic isolation is at the 0.02-degree cell level. Nearby cells may still occur in development. Legacy object identity remains unverified and undetected duplicates are possible. All data come from one snapshot, so this is not a temporal test or the formal P-02 final holdout.

| Partition | Rows | Groups | Cells |
|---|---:|---:|---:|
| Development | 8,038 | 2,042 | 151 |
| New object groups | 349 | 300 | 82 |
| New geographic cells | 86 | 76 | 59 |

The prepare phase froze the split, source hashes and grid before training. Three development validation folds contained 2,680, 2,679 and 2,679 rows. Each group appeared in one validation fold. Training reused the other two folds for each fit. Comparable prices were computed within each fold from its training rows, excluding the query group and, for training examples, an additional group fold.

The grid evaluated three feature sets, two loss/target combinations, depths 4/6/8, 200/500 trees and learning rates 0.04/0.10. There were 72 grid candidates and one fixed geography reference. CatBoost 1.2.10 ran with seed 20261108 and two threads. Selection minimized pooled development validation MAE, with grid order as the tie-break. Search used 219 cross-validation fits and two refits. It read the development CSV only. The two fitted models and CV scores were pinned before the test phase. A single-use local marker was created before either test CSV was read by evaluation.

| Configuration | Development CV MAE, EUR |
|---|---:|
| Best structural features | 36,917.03 |
| Best geography features | 28,602.21 |
| Best geography and comparables features | 28,722.16 |
| Fixed geography reference | 30,454.56 |

The selected candidate used geography, log-price RMSE, depth 8, 500 trees and learning rate 0.10. The reference used the R1 geography configuration refit on the same development data.

| One-time test | Reference MAE, EUR | Selected MAE, EUR | Reference median APE | Selected median APE |
|---|---:|---:|---:|---:|
| New object groups | 28,717.85 | 27,282.48 | 18.45% | 15.76% |
| New geographic cells | 18,295.52 | 17,840.67 | 24.40% | 25.02% |

For the 52 listings at or above 180,000 EUR in the new-groups test, the selected model underestimated the price by 51,537 EUR on average, versus 63,049 EUR for the reference. The cold-cell test has only two listings in that price band. The tests are now consumed. Expanding the search or changing the features after these results requires fresh evaluation data to make a new independent claim. The winner sits on the upper boundary of this grid for depth, iterations and learning rate.

Prepare, search, evaluation and a separate lock/score/model audit all exited 0. Search took 81.28 seconds under a 900-second parent timeout. The audit confirmed 73 unique configurations and the frozen winner, selection hash and model hashes.

| Artifact | SHA-256 |
|---|---|
| Manifest | `34273e6e480d1867126eeaf04e9f4affb4c0d53fc3394004afd91758e92f5183` |
| CV scores | `550dd749e15707014f739d7bc9f718bd12394a3f3fc502acc4fb918661fef9e5` |
| Selection | `97d4cf2f95cc7ba1d058e1475a1e627fd7c2a5d31f58df81a46f1935aadf59ab` |
| Test results | `e04e863d1ab67a186a31139f78147e8f51531635226ad67ee0a5d5302673a85a` |
| Selected model | `53876b7c306fa986b3ae9bf3598257123498aeb4e92f581dd80cfc987c01b0d2` |
