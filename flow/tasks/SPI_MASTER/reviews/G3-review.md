# G3 review report: SPI_MASTER

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Gate | `G3` |
| Stage | `S4_vplan` |
| Generated | `2026-12-09T12:39:28+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/SPI_MASTER/reviews/G3-review.md` |

## Recommendation

**PASS**

Deterministic checks pass. The human reviewer must still inspect the evidence and approve the gate explicitly.

## Deterministic checks

| Check | Result | Detail |
|---|---|---|
| task.yaml present | PASS | ok |
| stage directory present | PASS | ok |
| manifest present | PASS | ok |
| previous gates approved | PASS | ok |
| gate not already approved | PASS | ok |
| stage ready_for_review | PASS | status=ready_for_review |
| contract validation | PASS | ok |
| no open blockers | PASS | ok |
| no unresolved questions or waivers | PASS | ok |
| required outputs present | PASS | ok |
| evidence paths present | PASS | 8 path(s) checked |

## Open questions and waivers

None unresolved.

## Blockers

None open.

## Evidence files

| Evidence | Exists |
|---|---|
| `vplan.yaml` | yes |
| `coverage.yaml` | yes |
| `formal.yaml` | yes |
| `signoff.yaml` | yes |
| `g3_disposition.md` | yes |
| `vplan.yaml` | yes |
| `../S3_microarch/g2_disposition.md` | yes |
| `../S1_spec/model.py` | yes |

## Human approval

```bash
python -m rtlctl gate SPI_MASTER G3 --by "<reviewer>" --review-report "flow/tasks/SPI_MASTER/reviews/G3-review.md"
```

This report is evidence, not approval. The gate command is human-only.
