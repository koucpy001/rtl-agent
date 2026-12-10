# G3 review report: SPI_MASTER_VLG

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Gate | `G3` |
| Stage | `S4_vplan` |
| Generated | `2026-12-10T08:20:40+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/SPI_MASTER_VLG/reviews/G3-review.md` |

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
| evidence paths present | PASS | 9 path(s) checked |

## Open questions and waivers

None unresolved.

## Blockers

None open.

## Evidence files

| Evidence | Exists |
|---|---|
| `REUSE.md` | yes |
| `vplan.yaml` | yes |
| `coverage.yaml` | yes |
| `formal.yaml` | yes |
| `signoff.yaml` | yes |
| `../../SPI_MASTER/gates.yaml` | yes |
| `../../SPI_MASTER/reviews/G3-review.md` | yes |
| `../../SPI_MASTER/S4_vplan/manifest.yaml` | yes |
| `REUSE.md` | yes |

## Human approval

```bash
python -m rtlctl gate SPI_MASTER_VLG G3 --by "<reviewer>" --review-report "flow/tasks/SPI_MASTER_VLG/reviews/G3-review.md"
```

This report is evidence, not approval. The gate command is human-only.
