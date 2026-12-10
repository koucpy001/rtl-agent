# G2 review report: SPI_MASTER_VLG

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Gate | `G2` |
| Stage | `S3_microarch` |
| Generated | `2026-12-10T08:20:39+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/SPI_MASTER_VLG/reviews/G2-review.md` |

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
| `REUSE.md` | yes |
| `../../SPI_MASTER/S3_microarch/microarch.md` | yes |
| `../../SPI_MASTER/S3_microarch/fsm.md` | yes |
| `../../SPI_MASTER/S3_microarch/timing.md` | yes |
| `../../SPI_MASTER/S3_microarch/coding_plan.md` | yes |
| `../../SPI_MASTER/S3_microarch/g2_disposition.md` | yes |
| `../../SPI_MASTER/gates.yaml` | yes |
| `../../SPI_MASTER/S3_microarch/microarch.md` | yes |

## Human approval

```bash
python -m rtlctl gate SPI_MASTER_VLG G2 --by "<reviewer>" --review-report "flow/tasks/SPI_MASTER_VLG/reviews/G2-review.md"
```

This report is evidence, not approval. The gate command is human-only.
