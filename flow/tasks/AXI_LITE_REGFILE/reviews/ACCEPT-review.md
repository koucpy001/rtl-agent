# ACCEPT review report: AXI_LITE_REGFILE

| Field | Value |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Gate | `ACCEPT` |
| Stage | `S8_signoff` |
| Generated | `2026-12-11T15:08:43+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/AXI_LITE_REGFILE/reviews/ACCEPT-review.md` |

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
| context paths present | PASS | ok |
| evidence paths present | PASS | 31 path(s) checked |

## Open questions and waivers

None unresolved.

## Blockers

None open.

## Evidence files

| Evidence | Exists |
|---|---|
| `evidence/lint.log` | yes |
| `evidence/synth.log` | yes |
| `evidence/synth_lut4.log` | yes |
| `evidence/interface_check.log` | yes |
| `evidence/cdc_structure.log` | yes |
| `evidence/hash_audit.log` | yes |
| `evidence/hash_audit.json` | yes |
| `evidence/traceability_audit.log` | yes |
| `evidence/traceability_table.md` | yes |
| `evidence/model_selftest.log` | yes |
| `evidence/sim_smoke/smoke.log` | yes |
| `evidence/sim_smoke/smoke_summary.log` | yes |
| `evidence/sim_full/full.log` | yes |
| `evidence/sim_full/full_summary.log` | yes |
| `evidence/sim_full/regression_counts.yaml` | yes |
| `evidence/sim_full/assertions.log` | yes |
| `evidence/sim_full/coverage_functional.txt` | yes |
| `evidence/sim_full/coverage_cross.txt` | yes |
| `evidence/sim_full/coverage_summary.log` | yes |
| `evidence/sim_cov/coverage_code_summary.txt` | yes |
| `evidence/sim_cov/coverage_line_toggle.txt` | yes |
| `evidence/coverage_rerun.log` | yes |
| `evidence/formal/formal_summary.log` | yes |
| `evidence/formal_rerun.log` | yes |
| `evidence/formal_audit.log` | yes |
| `evidence/coverage_audit.log` | yes |
| `evidence/regression_audit.log` | yes |
| `evidence/delivery_build.log` | yes |
| `evidence/delivery_check.log` | yes |
| `evidence/git_status_s6_s7.log` | yes |
| `evidence/toolcheck.log` | yes |

## Human approval

```bash
python -m rtlctl gate AXI_LITE_REGFILE ACCEPT --by "<reviewer>" --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/ACCEPT-review.md"
```

This report is evidence, not approval. The gate command is human-only.

---

## Independent reviewer findings

Reviewer: independent gate reviewer (subagent). This review was read-only for
S0-S8 and `deliver/`. No `rtlctl gate` command was run. No S0-S8 file,
`task.yaml`, `gates.yaml`, or `deliver/` file was edited. Reviewer-owned writes
are this report, `reviews/accept_independent_audit_test.py`,
`reviews/accept_hashcheck.sha256`, and `reviews/accept_report_hash_check.py`.

### 1. Commands executed and results

| # | Command | Independent result |
|---|---|---|
| 1 | `python3 -m rtlctl review AXI_LITE_REGFILE ACCEPT` | Wrote this report; deterministic recommendation **PASS**. Generated `2026-12-11T15:08:43+00:00`; the deterministic section is kept unchanged above. |
| 2 | `python3 -m rtlctl validate AXI_LITE_REGFILE` | `AXI_LITE_REGFILE: contract valid` (run before and after the audit helper was added; still valid). |
| 3 | `python3 -m rtlctl status AXI_LITE_REGFILE` | S0/S1/S2/S3/S4/S5/S6/S7/S8 statuses as recorded; S8 `ready_for_review` (ACCEPT); G1/G2/G3 approved; ACCEPT pending; S8 q=0/b=0. S6 has q=1 (`S6-OQ1`, the VC-029 waiver); no other open question or blocker. |
| 4 | `python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews -p 'accept_independent_audit_test.py' -v` | **16/16 tests pass.** Covers all manifest hashes, gate order/no self-approval, S8 readiness, S6/S7 incident integrity, hard-gate logs, traceability/waivers, the 3-edge IRQ rationale, the VF-001/VF-002 gap, and the delivery view. |
| 5 | `cd deliver/AXI_LITE_REGFILE && sha256sum -c SHA256SUMS` | **136/136 entries OK**, 0 failures. |
| 6 | Independent hash recomputation | **198/198 manifest hash declarations match** (151 S0-S7 + 47 S8 input/output declarations); no mismatch, no missing file. |

### 2. Gate history and hash audit

| Gate | Stage | Status | Current manifest SHA-256 | Current review SHA-256 | Result |
|---|---|---|---|---|---|
| G1 | S1_spec | approved | `780e7ed40654fcd237ee467a22b83bb1b10e545a1652c86622dc934efbd0e67a` | `10717d32ce8ca5807a3757c328051c9df633e0d77f71139533b20e24b5c5cc68` | MATCH |
| G2 | S3_microarch | approved | `81e8bfb7b44559266be6eff59736e9b8ca0a5fd3b972d7d2172bc76e2658b25d` | `cd2a3c33c2b5b812db3ab140630063c864192381e1de481c0d0f60cdc67103e1` | MATCH |
| G3 | S4_vplan | approved | `0a362c18f615d90d8b099af1036a878b04538bc3caa1e911a25211f78575d95d` | `385f5464e9738c7c34ebcefb80ef9ed630d254d79fd045e9238fc4b2d483e65d` | MATCH |
| ACCEPT | S8_signoff | pending | pre-approval manifest `8e00a5f8f101df2a47ec04ec157ca034cb074086f012cacacb296a550933293b` | this report (final hash below) | human decision |

- Gate order is G1 → G2 → G3 → ACCEPT, with strictly increasing approval
  timestamps. No stage owner signed its own gate.
- G1 was reopened for the 2-cycle/read-after-write revision and re-approved;
  the current G1 review hash matches `gates.yaml`. The historical G1 approval
  record keeps only older hashes, not the superseded review bytes; this is a
  process-history observation, not a current hash mismatch.
- S8 manifest `status: ready_for_review`, `open_questions: []`,
  `blockers: []`; ACCEPT is pending with null reviewer/timestamp/hashes.
- S8's own hash audit (164 rows: 151 S0-S7 declarations + 12 S7 incident
  checks + 1 S6 self-record) reports 0 mismatch. The independent audit above
  additionally recomputes the 47 S8 manifest declarations and all 198
  declarations across S0-S8.
- S6/S7 incident: `S6_tb/manifest.yaml` is
  `6a3363e72e0c6c9576eff0c13961f7385e873d5fa754b287cb2698a3e79386c2`,
  exactly the value recorded as an S7 input. All 12 S7-recorded S6 evidence
  hashes match the current S6 files. The S7 `S6_RESULTS_DIR` incident did not
  alter S6 evidence.

### 3. Hard-gate evidence

| Item | Independent result | Evidence |
|---|---|---|
| Smoke | 40/40 passed; 0 failed | `evidence/sim_smoke/smoke_summary.log` |
| Full | 640/640 passed; 0 failed/timeout/skipped/waived | `evidence/sim_full/regression_counts.yaml`, `evidence/sim_full_stdout.log` |
| Assertions | 51 statements, 72 elaborated checks, 0 failures | `evidence/sim_full/assertions.log` |
| Lint | 0 errors / 0 warnings; status pass | `evidence/lint.log` |
| Synthesis | `check` 0 problems; 199 FF; 346 LUT4 vs 201/340 ±20% | `evidence/synth.log`, `evidence/synth_lut4.log` |
| Formal | 30/30 PASS; 27 prove + 3 bmc; bounded FP-016/FP-017/FP-029 depth 12; 0 fail/timeout/error | `evidence/formal/formal_summary.log`, per-FP logs |
| Functional coverage | 153/154; only `VC-029 sync_latency_2_samples` unhit | `evidence/sim_full/coverage_functional.txt` |
| Cross coverage | 102/102 | `evidence/sim_full/coverage_cross.txt` |
| Code coverage | line 96.43% (54/56); toggle 100.00% (1702/1702) | `evidence/sim_cov/coverage_code_summary.txt` |
| Delivery | 136/136 SHA-256 entries OK; required RTL/TB/sim/formal/regmap/model/README present | `deliver/AXI_LITE_REGFILE/SHA256SUMS` |

The two uncovered code lines are the `unique case` default branches in
`reg_block.sv` (annotated lines 119 and 193), not functional holes. The
Icarus elaboration was optional and timed out with an empty log; it is not a
must-pass item and is not used as evidence.

### 4. The two conditional items

#### 4.1 VC-029 `sync_latency_2_samples` (proposed waiver, not approved)

- F-051 requires the chain `irq_src_i -> ff1 -> ff2`, with the edge detect on
  `ff2` versus the previous `ff2_q`; it explicitly forbids edge detection on
  `ff1` or raw `irq_src_i`.
- The RTL matches that structure: `sync2_ff` drives `irq_sync`, `reg_block`
  registers `ff2_q <= irq_sync_i`, and `irq_rising = irq_sync_i & ~ff2_q &
  armed_q`. The S1 model implements the same `sync_ff1 -> sync_ff2 -> sync_q`
  shift and tests raw-high samples as `0, 0, rising` on samples 1, 2, 3.
- For an already-armed bit, a raw high therefore reaches `IRQ_STATUS` set on
  the third `aclk` edge, not the second. A two-sample bin would require the
  forbidden `ff1`/raw edge detect. `sync_latency_3_samples` is hit; the S4
  coverpoint still has all three bins, target `3 of 3`, `must_close: true`.
- No RTL, coverage, test, or assertion was weakened. The waiver remains
  `proposed, not approved`; `S6-OQ1` remains open and no human
  `resolved_by`/`waived_by` record exists. The S8 manifest deliberately keeps
  `open_questions: []` because the decision belongs to ACCEPT, not to S8.
- This is a human waiver decision (functional coverage stays 153/154), not a
  technical failure of the delivered RTL or evidence.

#### 4.2 VF-001/VF-002 missing S6 auxiliary logs

- The vplan evidence lists name `S6_tb/evidence/interface_check.log` and
  `S6_tb/evidence/cdc_structure.log`; both files are absent. `VS-001.log`
  (23/23 ports) and `VS-002.log` (7/7 CDC/RDC checks) exist and pass, with the
  detailed check output in `smoke.log`.
- S8 independently regenerated equivalent structural evidence in
  `S8_signoff/evidence/interface_check.log` (23/23 ports, directions/widths,
  no forbidden AXI4 ports) and `S8_signoff/evidence/cdc_structure.log`
  (single clock, wiring-only top, four approved instances, fanout/reset
  restrictions, two 2FF chains, four ASYNC_REG flops). The S8 check is an
  independent source-level implementation; S6 VS-001 also checks elaborated
  widths. The evidence is equivalent for this block.
- This is an evidence-path/documentation gap, not a functional evidence gap.
  The human may accept the S8 equivalents, or require the S6 owner to generate
  the two files before ACCEPT; the latter changes S6 manifest/evidence hashes
  and therefore requires a fresh S6/S8 signoff.

### 5. Reviewer notes and residual gaps

- The deterministic report's "no unresolved questions" check scans only the S8
  manifest. `S6-OQ1` is still open (`q=1` in `rtlctl status`); the human must
  resolve it with the VC-029 waiver decision and record that decision in the
  ACCEPT gate note. This is the principal procedural gap.
- No test weakening or coverage gaming was found: no `skip`/`xfail` markers,
  no `disable iff (1'b1)`, 51 SVA statements elaborate to 72 checks with 0
  failures, and the S4 coverage/waiver policy is unchanged.
- Formal assumptions are limited to boot reset, reset quiescence, AXI
  VALID/payload stability, and the documented FP-003 state cutpoint. No
  assumption encodes a response-timing, set-wins, or arming conclusion.
- Delivery README contains integration notes, timing/IRQ/error behavior,
  unsupported-use limits, the VC-029 condition, reproduction commands, and
  no unresolved interface issue.
- Residual risks R-001..R-010 are documented: no STA/DFT/silicon, no
  burst/ID/QoS/Region/multi-outstanding, bounded FP-016/017/029, transaction-
  level model limits, S6_RESULTS_DIR rerun hazard, S5/S6/S7 still
  `ready_for_review`, and optional Icarus timeout. The human must explicitly
  accept these in the ACCEPT note.

### 6. Top three risks

1. **VC-029 / S6-OQ1 closure.** If the human does not record the waiver and
   resolve `S6-OQ1`, functional coverage remains 153/154 and HG-003/HG-015
   remain open; 154/154 must not be claimed.
2. **VF-001/VF-002 evidence-path gap.** The S8 equivalents are independent and
   pass, but the vplan still cites two absent S6 paths. If the human does not
   accept equivalence, S6 must regenerate the files and S6/S8 hashes must be
   re-signed.
3. **Residual verification boundaries.** Formal FP-016/FP-017/FP-029 are
   bounded `bmc` depth 12; there is no STA/DFT/silicon result; the S1 model is
   transaction-level; and S6 reruns need explicit `S6_RESULTS_DIR`. These are
   acceptable only if explicitly accepted at ACCEPT.

### 7. Recommendation

Recommendation: PASS

All technical checks are green. The only open items are the documented VC-029
proposed waiver, the documented VF-001/VF-002 evidence-path gap with independent
S8 equivalents, and residual risks R-001..R-010. These require human acceptance
at ACCEPT, not a technical rejection of the delivered evidence.

## Conditions for human approval

1. **Approve the VC-029 waiver** for `sync_latency_2_samples` with the F-051 /
   3-edge rationale, owner `tb-engineer`, and review point ACCEPT; record the
   decision in `gates.yaml` and resolve `S6-OQ1`. Do not mark the bin waived
   before the human decision, and do not claim 154/154 until it is recorded.
2. **Accept the VF-001/VF-002 equivalent evidence**: `VS-001.log` (23/23),
   `VS-002.log` (7/7), and the S8 `interface_check.log`/`cdc_structure.log`.
   Alternatively, require the S6 owner to generate the two missing S6 logs;
   that changes S6 hashes and requires a fresh signoff.
3. **Accept residual risks R-001..R-010** in the ACCEPT note, including no
   STA/DFT/silicon, no bursts/IDs/multi-outstanding, bounded formal
   FP-016/FP-017/FP-029, transaction-level model limits, the `S6_RESULTS_DIR`
   rerun hazard, S5/S6/S7 still `ready_for_review`, and the optional Icarus
   timeout not being must-pass evidence.
4. **Confirm the hashes**: pre-approval S8 manifest
   `8e00a5f8f101df2a47ec04ec157ca034cb074086f012cacacb296a550933293b`,
   `deliver/AXI_LITE_REGFILE/SHA256SUMS` 136/136 OK, and the final hash of this
   report. `rtlctl gate` rewrites the S8 manifest with `approved_by`/`approved_at`
   and records the resulting post-approval manifest hash plus this report hash.
5. **Confirm the gate order and scope**: G1/G2/G3 are approved in order; S5,
   S6, and S7 remain `ready_for_review`; ACCEPT is the human gate that covers
   them. No open blocker exists.
6. **Confirm Icarus is not must-pass** and that its empty/timed-out log is not
   used as evidence.

Human approval command (human-only; the agent has not run and must not run it):

```bash
cd /data/opencode/rtl-agent
python3 -m rtlctl gate AXI_LITE_REGFILE ACCEPT \
  --by "<human reviewer>" \
  --review-report flow/tasks/AXI_LITE_REGFILE/reviews/ACCEPT-review.md \
  --note "Approve VC-029 sync_latency_2_samples waiver (2FF + 2nd-stage edge detect, 3-edge minimum; functional 153/154); accept S8 interface_check/cdc_structure as equivalent to the missing S6 auxiliary logs; accept residual risks R-001..R-010 (no STA/DFT/silicon, no bursts/multi-outstanding, bounded FP-016/017/029, transaction-level model, S6_RESULTS_DIR rerun hazard, optional Icarus smoke timed out and is not evidence)."
```

This report is evidence, not approval. The gate remains human-only.

**Final report SHA-256** (computed over all report bytes preceding this line): `d43613ceb7587c6a3bbe19c9f39a1492774ed52837f88a1f026b06dbef6e8452`
