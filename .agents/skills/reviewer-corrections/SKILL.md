---
name: reviewer-corrections
description: When independent independent reviewer findings arrive, apply only evidence-backed minimal corrections and request re-review.
---

# reviewer-corrections


## Trigger
Receiving `REV-*` or `BR-*` findings after assessment/migration/milestone review.

## Procedure
1. Read exact findings and referenced files; attempt safe reproduction.
2. Determine source/evidence of each finding; if unsupported, explain discrepancy with references.
3. Apply minimal correction for confirmed findings only; preserve original intent.
4. Re-run affected checks, update statuses only when fresh evidence supports them.
5. Stop before next feature milestone and prepare re-review handoff.

## Output
Table `Finding ID | Confirmed? | Files | Test result | Evidence | Remaining`, status `READY_FOR_RE-REVIEW`.
