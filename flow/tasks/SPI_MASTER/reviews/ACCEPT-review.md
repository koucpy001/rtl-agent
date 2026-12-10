# ACCEPT review report: SPI_MASTER

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Gate | `ACCEPT` |
| Stage | `S8_signoff` |
| Generated | `2026-12-10T01:17:05+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/SPI_MASTER/reviews/ACCEPT-review.md` |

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
| evidence paths present | PASS | 22 path(s) checked |

## Open questions and waivers

None unresolved.

## Blockers

None open.

## Evidence files

| Evidence | Exists |
|---|---|
| `../gates.yaml` | yes |
| `../reviews/G3-review.md` | yes |
| `evidence/lint.log` | yes |
| `evidence/synth.log` | yes |
| `evidence/formal_rerun.log` | yes |
| `evidence/sim_smoke/smoke.log` | yes |
| `evidence/sim_full/full.log` | yes |
| `evidence/coverage/coverage_line_toggle.txt` | yes |
| `evidence/model_selftest.log` | yes |
| `evidence/hash_audit_post.log` | yes |
| `evidence/traceability_audit.log` | yes |
| `evidence/delivery_build.log` | yes |
| `../../../../deliver/SPI_MASTER/SHA256SUMS` | yes |
| `../S6_tb/sim/results/regression_counts.yaml` | yes |
| `../S6_tb/sim/results/coverage_functional.txt` | yes |
| `../S6_tb/sim/results/coverage_cross.txt` | yes |
| `../S6_tb/sim/results/assertions.log` | yes |
| `../S6_tb/formal/formal_summary.log` | yes |
| `../S7_debug/triage.md` | yes |
| `../S7_debug/failures.yaml` | yes |
| `evidence/icarus.log` | yes |
| `evidence/icarus_retry.log` | yes |

## Human approval

```bash
python -m rtlctl gate SPI_MASTER ACCEPT --by "<reviewer>" --review-report "flow/tasks/SPI_MASTER/reviews/ACCEPT-review.md"
```

This report is evidence, not approval. The gate command is human-only.

---

# Independent reviewer findings

Reviewer: independent gate review (subagent), separate from the `signoff-auditor`
who produced S8. No RTL, TB, spec, verification plan, S8, deliver, or manifest
source/artifact file was edited, and no `rtlctl gate` command was run. The
authorized `rtlctl formal` re-run regenerated only unhashed sby work
directories; the 143/143 post-rerun audit confirms no hashed artifact changed.
The only reviewer-owned writes are this report and the audit helper
`reviews/accept_audit_test.py`.

## 1. Deterministic review result

`python3 -m rtlctl review SPI_MASTER ACCEPT` -> **PASS**. All 11 deterministic
checks in the canonical section above pass; the recommendation is kept as
**PASS**.

## 2. Independent commands and results

| # | Command | Independent result |
|---|---|---|
| 1 | `python3 -m rtlctl review SPI_MASTER ACCEPT` | PASS; report written |
| 2 | `python3 -m rtlctl validate SPI_MASTER` | `SPI_MASTER: contract valid` (run before and after the formal re-run) |
| 3 | `python3 -m rtlctl status SPI_MASTER` | S0-S7 `approved`, S8 `ready_for_review`, ACCEPT `pending`; q=0, b=0 for every stage |
| 4 | `python3 -m rtlctl lint SPI_MASTER` | exit 0; Verilator 5.055; **0 errors, 0 warnings** |
| 5 | `python3 -m rtlctl synth SPI_MASTER --top spi_master_top` | exit 0; Yosys `CHECK` **0 problems**; 1712 cells, 385 FF; 1 planned FIFO-memory-to-registers warning |
| 6 | `python3 -m rtlctl formal SPI_MASTER` | exit 0; **24/24** sby configs pass |
| 7 | `python3 -m unittest discover -s flow/tasks/SPI_MASTER/reviews -p 'accept_audit_test.py' -v` | OK (4 tests); hash/count audit below |
| 8 | `sha256sum -c deliver/SPI_MASTER/SHA256SUMS` | **41/41 OK** |
| 9 | `python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence -p 'audit_hashes_test.py' -v` | cross-check: **143/143** S0-S7 outputs; G1/G2/G3 and G3-review hashes MATCH |
| 10 | full regression re-run | **not run** (per review instruction to avoid the 4-minute full run); verified from the hash-anchored S8 raw logs instead |

The formal re-run was executed after the S8 audit. A subsequent
`rtlctl validate` and the S8 hash audit still reported 143/143, so the re-run
did not mutate the hashed S6 formal artifacts.

## 3. Hash and integrity audit

Independent recomputation of every manifest output (S0-S8), plus every manifest
input with a recorded hash:

| Stage | Hashed outputs | Match | Mismatch/missing | Directory/no-hash entries | Hashed inputs | Input snapshots matching |
|---|---:|---:|---:|---:|---:|---:|
| S0_intake | 1 | 1 | 0 | 0 | 0 | 0 |
| S1_spec | 4 | 4 | 0 | 0 | 2 | 1 |
| S2_arch | 4 | 4 | 0 | 0 | 8 | 6 |
| S3_microarch | 5 | 5 | 0 | 0 | 0 | 0 |
| S4_vplan | 5 | 5 | 0 | 0 | 15 | 14 |
| S5_rtl | 5 | 5 | 0 | 1 (`rtl/core/`) | 20 | 20 |
| S6_tb | 116 | 116 | 0 | 2 (`tb/`, `results/coverage/annotated/`) | 20 | 20 |
| S7_debug | 3 | 3 | 0 | 1 (`patches/`) | 17 | 17 |
| S8_signoff | 7 | 7 | 0 | 0 | 23 | 23 |
| **Total** | **150** | **150** | **0** | **4** | **105** | **101** |

- **S0-S7 outputs: 143/143 match** (the S8 143/143 claim is independently
  confirmed). **S8 outputs: 7/7 match.**
- Gate records: G1, G2, G3 manifest hashes MATCH; the G3 review report hash
  MATCHes both `gates.yaml` and the current `reviews/G3-review.md`
  (`1eee1454...a660f`). ACCEPT remains `pending`.
- Delivery: `deliver/SPI_MASTER/` contains 41 delivered files plus
  `SHA256SUMS`; the 41 entries verify with `sha256sum -c`. The delivery README
  documents the runnable S6-relative tree.
- Four **historical input-snapshot** drifts were found (not output integrity
  failures):
  - `S1_spec` -> `../S0_intake/manifest.yaml`: recorded `20e2476c...ec3`,
    current `f6a14b4e...16d`.
  - `S2_arch` -> `../gates.yaml`: recorded `b5cff325...fe5`, current
    `b46b64e1...a95`.
  - `S2_arch` -> `../S0_intake/manifest.yaml`: recorded `20e2476c...ec3`,
    current `f6a14b4e...16d`.
  - `S4_vplan` -> `../gates.yaml`: recorded `63fe3c1c...a93`, current
    `b46b64e1...a95`.

  `gates.yaml` is expected to change when a human approves a later gate, so the
  S2/S4 gate-snapshot drift is explainable. The S0 manifest hash drift is less
  explainable: the current S0 manifest (`version: 3`, `updated_at` equal to
  `created_at`) differs from the snapshot taken by S1/S2. It does not affect
  any output hash and S0's own output (`task.yaml`, `7026756b...`) matches, but
  the history should be acknowledged.

## 4. Raw S8 evidence cross-check

| Claim | Raw evidence checked | Independent count |
|---|---|---|
| Smoke 70/70 | `evidence/sim_smoke/smoke.log`: 10 x `TESTS=7 PASS=7 FAIL=0 SKIP=0`; `SMOKE: PASS` | 70/70, 0 fail/skip |
| Full directed 38/38 | `evidence/sim_full/full.log`: `TESTS=38 PASS=38 FAIL=0 SKIP=0`; `FULL DIRECTED: PASS` | 38/38 |
| Full seeds 600/600 | `full.log`: 120 `PASS seed <n>` lines; `FULL SEEDS: PASS (120 seed(s))` | 120 x 5 = 600/600 |
| Full combined 638/638 | `full.log`: `FULL: PASS (directed suite + seeds)` | 638/638 |
| Formal 24/24 | `formal_rerun.log`: 24 `== FP-*.sby: pass`; `formal_summary.log`: 24 pass | 24/24 |
| Functional 217/217 | `coverage_functional.txt`: 217 `: hit`; no waived/missing/unhit line | 217/217 |
| Cross 102/104 + 2 waivers | `coverage_cross.txt`: 102 `: hit`, 2 `: waived`, 104 lines total; `coverage.log` reports `102/104` and the two CX-004 names | 102 hit + 2 approved |
| Line/toggle 99.0% / 92.1% | `coverage_line_toggle.txt`: `103/104`, `1601/1738`; branch `0/0` report-only | 99.0% / 92.1% |
| Assertions 0 | `assertions.log`: declared `AssertionError occurrences: 0`, failure-marker occurrences: 0; full log `FAIL=0` | 0 |
| Model self-test | `model_selftest.log`: `SPI_MASTER S1 model self-test: PASS` | PASS |
| Delivery 41 hashes | `build_delivery.log`; `SHA256SUMS`; `sha256sum -c` | 41/41 OK |

The full regression was not independently re-executed; this review relies on
the S8 raw logs being hash-anchored and on the 143/143 post-rerun audit. That is
a review limitation, not a failure of the S8 package.

## 5. Traceability spot-check (F -> VF -> scenario -> evidence)

Every row below was checked against `S4_vplan/vplan.yaml`,
`S4_vplan/formal.yaml`, and the named test in
`S6_tb/sim/results/full_directed.log` / `S8_signoff/evidence/sim_full/full_directed.log`.

| F | VF | Scenario(s) | Concrete evidence | Independent check |
|---|---|---|---|---|
| F-013 | VF-012 | VS-017, VS-018, VS-065 | `test_vs017_vs018_divider_and_frame_timing`; `test_vs064_vs065_vs066_boundary_writes`; `test_cov_cx001_cx003_div_modes` (complete DIV=65535 frame, 15.22 ms sim); FP-002, FP-003 | All listed tests `passed`; both formal logs pass; DIV=65535 hold bin `hit` |
| F-023 | VF-022 | VS-039 | `test_vs038_vs039_cs_hold_busy`; FP-015 | Test `passed`; FP-015 `bmc` depth 24 `DONE (PASS)` |
| F-030 | VF-028 | VS-048, VS-010 | `test_vs045_vs046_vs047_vs048_vs049_fifo_matrix`; `test_vs010_rx_read_at_completion_full`; `test_cov_cx004_cx007_rx_full`; FP-007 | All three tests `passed`; FP-007 pass; CX-004 full/discard bins hit or approved |
| F-040 | VF-037 | VS-061, VS-062 | `test_vs058_vs061_tx_done_timing_and_irq`; `test_random_irq_equation`; FP-013 | Tests `passed`; FP-013 pass; IRQ equation property closed |
| F-042 | VF-038 | VS-043, VS-044 | `test_vs016_vs043_vs051_start_gating_and_preload`; `test_vs023_vs044_single_clock_one_cs_analysis`; `tool_report.md#one-cs`; FP-014 | Tests `passed`; one-CS structural claim present; FP-014 pass |
| F-044 | VF-039 | VS-052, VS-059 | `test_vs052_simultaneous_push_pop`; `test_vs053_vs059_w1c_and_overflow`; FP-005, FP-006 | Tests `passed`; both formal properties pass |
| F-046 | VF-006 | VS-008 | `test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix`; FP-016 | Test `passed`; FP-016 pass |
| F-048 | VF-011 | VS-023 | `test_vs023_vs044_single_clock_one_cs_analysis`; `tool_report.md#single-clock`; lint/synth | Test `passed`; structural analysis present; single clock verified |

The 48/48 F and 39/39 VF traceability audit (`traceability_audit.log`) passes
**only after substituting the real `full_directed.log` test names for the
vplan's non-existent `VS-*.log` names**. That substitution is the substance of
GAP-DOC-01; the tests themselves exist and pass.

No must-pass F or VF is waived wholesale: `vplan.yaml` reports 39/39 VF
`must_pass: true`; W-001 is an unsupported software case, W-COV-001 is one
unregistered special cross bin, W-COV-002 is limited to illegal-state
line/toggle, and the two CX-004 bins are logically impossible under the frozen
F-030/pre-cycle policy.

## 6. Gap disposition

| ID | Real? | Classification | Does it block ACCEPT? | Required human disposition |
|---|---|---|---|---|
| GAP-DOC-01 | Yes: 119 `VS-*.log` evidence names in `vplan.yaml` were never materialized | Documentation/traceability drift, not a verification failure. The scenarios are named cocotb tests in `full_directed.log` and 38/38 pass | **No**, provided the human accepts the S8 evidence index as the operative evidence map. If the vplan is treated as a strict frozen contract, send back to S4 for a new G3-reviewed revision | Record acceptance of the S8 test-name mapping, or require the S4/G3 revision |
| GAP-DOC-02 | Yes: 12 `assertions_*.log` references (5 unique files) were never materialized | Documentation. S6 uses cocotb assertions, `SpiMonitor.assert_clean()`, one honest `assertions.log`, and 24 sby runs for formal properties | **No**, with the same S8-index disposition | Record that `assertions.log` + test-level assertions + formal logs are the accepted evidence |
| GAP-WAIVER-01 | Yes: `coverage.yaml` `waiver_policy.required_fields` includes `expiry`, but W-COV-001/W-COV-002, W-001, and the CX-004 approvals have no expiry field | Metadata; approvals and rationales exist | **No**, but ACCEPT is the stated revalidation point. If the policy is read as requiring expiry before approval, this is a precondition | Confirm/set the expiry or explicitly accept ACCEPT as the revalidation point; record the decision |
| GAP-FORMAL-01 | Yes: `formal.yaml` planned FP-015 as `prove` depth 8; `FP-015.sby` is `mode bmc`, depth 24 | Plan-sanctioned fallback (formal.yaml FP-015 `fallback`); bounded proof passes; residual risk RR-03 recorded | **No verification failure**, but HG-005 asks for a G3-approved bounded downgrade. The S4 `g3_disposition.md` does not explicitly name FP-015; only the plan's generic fallback does | Explicitly re-accept the FP-015 bounded proof at ACCEPT, or require a G3 formal-plan amendment |
| Icarus not run | Yes: attempt 1 failed on `iverilog` flags; attempt 2 compiled RTL but failed cocotb/Python embedding (`PYTHONHOME` mismatch) | Tool-flow limitation, not an RTL compile failure; R-009; no must-pass item depends on Icarus | **No**, with recorded disposition | Accept Verilator-only signoff, or require an Icarus environment fix as a follow-up |
| G1/G2 review records absent | Yes: only `G3-review.md` exists; `gates.yaml` G1/G2 have no `review_report`/`review_sha256` | Process-record gap. The project `AGENTS.md` says every gate gets a review report; the task-specific brief appears to require only the G3 report | **No design-evidence failure**; gates are approved and hashes match | Acknowledge the exception or require record remediation; do not silently treat it as a G3-only requirement without a decision |
| G1 approver string | Literal `Gl-reviewer` confirmed; no `G1-reviewer` string exists elsewhere; no G1 review report to corroborate | Metadata/identity observation | **No**, gate order and approval are intact | Confirm whether `Gl-reviewer` is a handle or a typo; correct through the authorized human process only |

## 7. Additional observations

1. **S8 evidence claim is overbroad for question attribution.** `evidence.md`
   line 91 says every question is resolved/waived with a `resolved_by` or
   `waived_by`. The manifests actually store:
   - S1 Q1-Q11: `status: resolved`, `needed_from: human`, resolution text,
     `resolved_at`, but no `resolved_by`;
   - S3 G2-R1..G2-R8: `status: resolved`, `needed_from: G2 reviewer`,
     resolution text, but no `resolved_by`;
   - S6-Q1: `status: resolved`, resolution text, no `resolved_by` (TB-internal
     resolution).
   None is open, and the S1/S3 dispositions are covered by the human G1/G2
   approvals. The S8 sentence should be read as "resolved or waived under the
   gate approvals", not as a literal field-level claim.

2. **No test weakening found.** The five RTL hashes are identical in the S5
   manifest, the S6 inputs, and the current files. The S6/S7 logs are
   hash-anchored. S7's near misses are TB/harness fixes (APB sample timing,
   reset phase, IRQ coherent sampling, formal harness formulation), not RTL
   changes. I did not re-run the full regression, so this conclusion rests on
   the hash audit and the S8 raw logs.

3. **No property-removing formal assumptions found.** A grep over
   `S6_tb/formal/*.sv` and `*.sby` found no `assume` statements. FP-015's
   property checks `busy == (state != IDLE)` and the SCLK idle-level relation
   without assuming them; the generated SMT2 initial-state constraints are
   standard reset/formalff handling.

4. **Delivery wording.** `tool_report.md` says "copied 42 files (including
   README.md)" and "SHA256SUMS has 41 entries covering every delivered file
   except itself." The tree has 41 delivered files plus `SHA256SUMS`; the 41
   entries cover exactly those 41 files and `sha256sum -c` passes. The "42"
   count includes the generated `SHA256SUMS`; this is a wording inconsistency,
   not a delivery gap.

5. **Coverage provenance.** Functional/cross closure is emitted by the 38-test
   directed suite; the 120 random seed processes are not aggregated. The
   directed suite alone reaches 217/217 and 102/104 + 2 approved waivers, so
   closure is unaffected; the S8 report states this correctly (OBS-03).

## 8. Final independent recommendation

**Recommendation: PASS** — the delivered evidence is sufficient for ACCEPT,
subject to the human dispositions in the next section. The deterministic
report's PASS is consistent with the independent checks. This report is
evidence, not approval; the human still owns the ACCEPT decision.

If the human treats the FP-015 bounded proof as not G3-approved, the missing
G1/G2 review records as gate-blocking, or the vplan path drift as requiring a
new G3 revision, do not approve ACCEPT until those items are resolved.

---

## Conditions for human approval

The human reviewer should decide and record each of the following before or
with the ACCEPT gate:

1. **GAP-WAIVER-01 — waiver expiry.** Confirm/set the expiry (or explicitly
   accept ACCEPT as the revalidation point) for W-001, W-COV-001, W-COV-002,
   and the two CX-004 approvals. The approvals and rationales exist; the
   `coverage.yaml` waiver policy requires an `expiry` field that the records do
   not contain.
2. **GAP-FORMAL-01 — FP-015 bounded re-accept.** Explicitly re-accept FP-015
   as `bmc` depth 24 (planned `prove` depth 8). The plan's fallback text and
   S6-A9/S7 RR-03 support this, but `g3_disposition.md` does not name FP-015.
   If not re-accepted, require a G3 formal-plan amendment before ACCEPT.
3. **GAP-DOC-01/GAP-DOC-02 — documentation drift.** Accept the S8 evidence
   index's concrete test/log paths as the operative evidence map, with the
   vplan `VS-*.log` / `assertions_*.log` names treated as stale, or send the
   vplan back to S4 for a new G3-reviewed revision. The underlying tests exist
   and pass.
4. **Icarus not run.** Accept Verilator 5.055 as the signoff simulator and
   record Icarus as not run (R-009, two attempts documented), or require an
   Icarus/cocotb environment fix as a follow-up. No must-pass evidence depends
   on Icarus.
5. **G1 approver identity.** Confirm whether `Gl-reviewer` in `gates.yaml` is
   the intended approver handle or a typo for `G1-reviewer`. The string is
   literally recorded; there is no G1 review report to corroborate it. Correct
   it only through the authorized human process.
6. **G1/G2 review-record exception.** Acknowledge that G1/G2 were approved
   without recorded `review_report`/`review_sha256` and without
   `reviews/G1-review.md` / `reviews/G2-review.md`, or require the missing
   process record to be remediated. This is a process-record gap, not a
   design-evidence failure.
7. **Question-attribution metadata.** Confirm that the S1 Q1-Q11 and S3
   G2-R1..G2-R8 resolutions are accepted under the G1/G2 human approvals even
   though the manifests do not store a `resolved_by` field, and that S6-Q1 is
   accepted as a TB-internal resolution.
8. **Input snapshot drift.** Acknowledge the four historical input-snapshot
   drifts (S1/S2 toward the S0 manifest; S2/S4 toward `gates.yaml`). No output
   hash is affected; the S8 manifest's 23 inputs all match.

Approval command (human only):

```bash
python3 -m rtlctl gate SPI_MASTER ACCEPT --by "<human reviewer>" \
  --review-report "flow/tasks/SPI_MASTER/reviews/ACCEPT-review.md"
```

This report is evidence, not approval. The gate command is human-only.
