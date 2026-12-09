# G3 disposition: SPI_MASTER S4 verification plan

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S4_vplan` |
| Gate | `G3` |
| Owner | `verif-planner` |
| Disposition source | G3 reviewer decision |
| Status | Dispositions recorded; G3 approval remains a human action |
| Design impact | None. No RTL, TB, G1 interface/register-map, or G2 microarchitecture change. |
| Plan baseline | 39 VF / 67 VS / 33 VC (217 functional bins) / 11 CX (104 cross bins) / 19 FP |

This file records the G3 reviewer's acceptance of the full verification plan and
the five review items `Q-S4-1` through `Q-S4-5`. It does not mark G3 approved;
the human reviewer runs `python -m rtlctl gate SPI_MASTER G3 --by <reviewer>`.
The dispositions are consistent with `g2_disposition.md`; they do not change the
G1 interface, the register map, or the G2 microarchitecture.

---

## 1. Accepted plan baseline

The G3 reviewer accepted:

- 39 verification features (`VF-001`..`VF-039`), all must-pass;
- 67 scenarios (`VS-001`..`VS-067`) with stimulus, expected result, and pass/fail criteria;
- 33 functional coverpoints (217 bins), 11 cross coverpoints (104 bins), and 4 analysis checks;
- 19 formal properties (`FP-001`..`FP-019`), all must-pass;
- the 12 hard gates and the smoke/full regression tiers in `signoff.yaml`.

No requirement is orphaned: all 48 `F-001`..`F-048` requirements map to at least
one `VF-xxx` and to coverage traceability. The G2 boundary items `G2-R1` through
`G2-R8` are mapped in `vplan.yaml#g2_coverage`.

---

## 2. Decisions and consequences

| ID | Decision | Disposition | Consequence for S5 | Consequence for S6 | Consequence for S8 |
|---|---|---|---|---|---|
| `Q-S4-1` / `W-001` | Accept the unsupported-case disposition for a mid-burst CPOL/MODE change. | Waived, not a pass/fail scenario. The G2-R2 software constraint applies: `MODE`/`CPOL`/`LOOPBACK` may only change while `STATUS.BUSY = 0`. Residual protocol risk `R-001` remains. | Implement the G2-R2 boundary behavior as frozen in `fsm.md`; do not add a new mode-change gate or change the CS policy. No RTL change is requested by G3. | Do not create a test that requires a mid-burst CPOL waveform. Test idle-time MODE changes (`VS-020`, `VS-021`) and keep the TB advisory that flags a MODE write while `BUSY = 1`. | Record `W-001` and residual risk `R-001` in the signoff report and evidence index. It is a waived unsupported case, not a coverage hole. |
| `Q-S4-2` / `W-COV-001`, `W-COV-002` | Approve the two coverage waivers. | `W-COV-001` excludes the `CX-001` mid-burst CPOL cross bin. `W-COV-002` covers illegal-state line/toggle only if synthesis optimizes the `2'b11` branch. `FP-001` still proves state legality and recovery. | No RTL change. The illegal-state recovery branch stays as specified; if synthesis optimizes it, that is acceptable because `FP-001` is the safety evidence. | Keep all other functional and cross bins mandatory. Do not exclude any additional bin. Report the single `CX-001` exclusion and the possible line/toggle gap. | Report both approvals in the coverage-closure section. Do not count the excluded cross bin as an open hole; list `W-COV-001`/`W-COV-002` with the approved rationale. |
| `Q-S4-3` | Accept the formal abstraction that fixes `DIV` to 0 or 1 for `FP-002`/`FP-003`/`FP-012`/`FP-019`. | Accepted. Simulation covers `DIV = 2..65535`. Record residual risk `R-003`. This is a formal abstraction, not a waiver of `F-013`. | No RTL change. The 16-bit divider must still implement `(DIV + 1)` half-periods for the full range. | Run the four properties at DIV=0 and DIV=1, and run the full DIV sweep in `VS-017`/`VS-018`, including one complete `DIV=65535` frame in full regression. | Record `R-003` in the residual-risk section. Do not claim formal proof of `F-013` for `DIV > 1`; cite the simulation sweep. |
| `Q-S4-4` | Accept the smoke-budget fallback. | Accepted. If smoke exceeds two minutes, move the longest directed scenarios to full first; never reduce seeds or delete scenarios. | No impact. | Measure and record smoke wall time. Apply the fallback only by moving directed scenarios to full; keep the fixed seed lists. | Verify the smoke budget and seed counts in `evidence.md`; report if the fallback was used and which scenarios moved. |
| `Q-S4-5` | Accept branch coverage as report-only. | Accepted. Branch coverage is reported but has no numeric gate. Line >= 95% and toggle >= 85% remain hard gates in `signoff.yaml`. | No impact. | Report branch/expression coverage if the tool provides it; keep line and toggle targets unchanged. | Check the line/toggle hard gates from `signoff.yaml`; report branch coverage as information only. |

---

## 3. What did not change

This disposition does not change:

- the G1 pin list, register map, or `F-001..F-048`;
- the G2 module partition, FSM, FIFO/engine policy, reset strategy, or timing
  estimates;
- the verification baseline counts (39/67/33/11/19);
- the must-pass status of any `VF-xxx` or `FP-xxx`;
- any RTL or TB file.

The only edits are the S4 records: `vplan.yaml` `W-001` status, `coverage.yaml`
`W-COV-001`/`W-COV-002` status, the S4 manifest questions/evidence, and this
disposition file.

---

## 4. Residual risks carried to S8

| ID | Risk | Owner | Where recorded |
|---|---|---|---|
| `R-001` | Mid-burst CPOL/MODE change is unsupported; software may violate the slave protocol if it ignores the `BUSY = 0` constraint. | software integration + verif-planner | `signoff.yaml#residual_risks`, S8 evidence |
| `R-003` | Formal `FP-002`/`FP-003`/`FP-012`/`FP-019` prove `DIV = 0/1` only; `DIV > 1` is simulation evidence. | tb-engineer | `signoff.yaml#residual_risks`, formal log |
| `W-COV-001` | One `CX-001` cross bin is excluded as unsupported. | G3 reviewer | `coverage.yaml#waivers`, S8 evidence |
| `W-COV-002` | Illegal-state line/toggle may be uncovered if synthesis optimizes `2'b11`; `FP-001` is the safety evidence. | G3 reviewer | `coverage.yaml#waivers`, S8 evidence |

`R-004` (full `DIV=65535` frame) remains a full-regression requirement, not a
waiver: full regression runs one complete frame at the maximum divider.

---

## 5. Gate status

This file records dispositions only. G3 is **not** approved until the human
reviewer runs the gate command. The stage remains `ready_for_review` with no
open blockers and no pending S4 questions.
