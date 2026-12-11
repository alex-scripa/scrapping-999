# P-02 exploratory apartment-sale comparables

This follow-up uses the exact [R1 dataset and split](lightweight-apartment-sale-r1.md), with 2,949 training and 551 validation rows. The two R1 models were reloaded after their hashes were checked. One CatBoost model was fitted with two additional features, the median EUR per m² and the count of contributing groups. The same model parameters and feature order were retained, with the two features appended. No database or raw backup access was required.

References come from the training set and exclude the query's group. For training queries, the query's entire group fold is also excluded, using five folds assigned by group ID modulo five. A reference must be within approximately 5 km based on coarse cell centers, within 25% of the query's area, and within one room. Up to 15 nearest distinct groups contribute one listing each. The median is missing below three groups. The feature was available for 2,841 of 2,949 training rows and 526 of 551 validation rows.

| Model | MAE, EUR | Median APE | WAPE | Within 5% |
|---|---:|---:|---:|---:|
| Without geography | 33,936.00 | 21.77% | 26.14% | 15.61% |
| With geography | 27,342.59 | 19.19% | 21.06% | 13.25% |
| With geography and comparables | 26,847.16 | 17.83% | 20.68% | 16.33% |

Adding comparables reduced validation MAE by 495.43 EUR or 1.81%. The paired 95% interval for the improvement was −866 to +1,577 EUR, using 2,000 bootstrap resamples of validation groups. It includes zero. Validation was reused from R1, so this is a development result. Legacy identities are unverified and the interval does not account for residual cross-group duplicates or generalization to new locations or dates.

The 87 validation listings at 180,000 EUR and above had MAE 70,016 EUR and mean signed error −60,510 EUR for the comparables model. The 90 listings below 70,000 EUR had mean signed error +9,702 EUR. The 94 apartments at 90 m² and above had MAE 49,704 EUR. The report contains price and area bins and aggregate geographic cells with at least 15 observations. These are grid cells rather than administrative districts.

The command exited 0 with a 120-second parent timeout. The readback check exited 0. It confirmed that changing validation labels leaves the neighbor features identical, and a controlled fixture verified group and fold exclusion and unique contributing groups. Reloading the saved candidate reproduced its validation metrics.

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -B scripts/p02_lightweight_comparables.py --r1 runtime/exports/p02-lightweight-apartment-sale-r1 --output runtime/exports/p02-lightweight-apartment-sale-r2
```

| Artifact | SHA-256 |
|---|---|
| Runner | `1b25dab9f0e5a09ece121480aed78a9a6c1634437baa1dfff5c1a3f325599c0c` |
| Report | `b29d71fe9ce615543fac92687213a60b4d8a1a3b9652a83c85aa3a1f453da647` |
| Candidate model | `8f71c5c1c9f313b26e0d1072af731de9ce9ac09334eed1ed6bbaf0e0dda97355` |
