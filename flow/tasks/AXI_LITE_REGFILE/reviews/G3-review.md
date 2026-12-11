# G3 review report: AXI_LITE_REGFILE

| Field | Value |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Gate | `G3` |
| Stage | `S4_vplan` |
| Generated | `2026-12-11T05:09:22+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/AXI_LITE_REGFILE/reviews/G3-review.md` |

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
| design grilling record | PASS | grill.md present |
| evidence paths present | PASS | 3 path(s) checked |

## Open questions and waivers

None unresolved.

## Blockers

None open.

## Evidence files

| Evidence | Exists |
|---|---|
| `grill.md` | yes |
| `evidence/check_plan.py` | yes |
| `evidence/plan_check.log` | yes |

## Human approval

```bash
python -m rtlctl gate AXI_LITE_REGFILE G3 --by "<reviewer>" --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/G3-review.md"
```

This report is evidence, not approval. The gate command is human-only.

---

## Reviewer notes

Reviewer: independent gate reviewer (subagent). This re-review was read-only for
S0-S4. The only reviewer-owned writes are this report and the audit helpers
`reviews/g3_independent_audit_test.py` and `reviews/g3_report_hash_check.py`,
both under `reviews/`. No S0, S1, S2, S3, S4, `task.yaml`, `gates.yaml`, RTL,
TB, spec, or microarchitecture file was edited. No `rtlctl gate`, `rtlctl stage`,
or `rtlctl report` command was run. G3 remains `pending`.

The deterministic `rtlctl review` section above reports PASS. The independent
checks below support PASS: the previous FAIL conditions are resolved, the
per-item evidence index is now complete, and the formal/budget fixes are
implemented. This report is evidence, not approval; the human still owns the
decision.

## Independent reviewer findings

### 1. Commands executed and results

| # | Command | Independent result |
|---|---|---|
| 1 | `python3 -m rtlctl review AXI_LITE_REGFILE G3` | Wrote the deterministic report; tool recommendation **PASS**. The deterministic section is kept above; only this append was added. |
| 2 | `python3 -m rtlctl validate AXI_LITE_REGFILE` | `AXI_LITE_REGFILE: contract valid` (before and after the audit helper update). |
| 3 | `python3 -m rtlctl status AXI_LITE_REGFILE` | S0/S1/S2/S3 `approved`; S4 `ready_for_review`; S5-S8 `draft`; G1/G2 `approved`; G3/ACCEPT `pending`; q=0 and b=0 for every stage. |
| 4 | `make -C flow/tasks/AXI_LITE_REGFILE/S4_vplan/evidence plan-check` | `PASS: all deterministic S4 plan checks`; counts `F=57, VF=31, VS=45, VC=35/154, CX=12/102, FP=30, HG=16, GQ=28, VS evidence=45, FP evidence=30, VF evidence links=96`. |
| 5 | `python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews -p 'g3_independent_audit_test.py' -v` | **24/24 tests pass.** Covers all S4 input/output hashes, status/gate state, counts, F/VF/VS/FP/VC/CX traceability, per-item evidence completeness, VF closure, formal fixes, budget consistency, coverage interactions, reset/IRQ/error planning, grill closure, and S4 hygiene. |
| 6 | `sha256sum` of the S4 manifest, outputs, and the G1/G2 reports | All S4 manifest input/output hashes match; G1/G2 gate hashes match the current manifests and review reports. See §2. |

### 2. Hash audit

S4 manifest:
`flow/tasks/AXI_LITE_REGFILE/S4_vplan/manifest.yaml`
= `6513a67ce8e48a4072ffca358ed1910634ce3bb1079f0467c573fb89be0fb64e`.

| S4 output | SHA-256 | Manifest record | Result |
|---|---|---|---|
| `vplan.yaml` | `91911192b39ddc3ee0f4f28223d07bb3f3855f19650aa3d6acc1ef01a57f8a8b` | `91911192...` | **MATCH** |
| `coverage.yaml` | `ce3ba5ecfe707ad2ec800bc2bca6257e73c857f8a955e73b51db0af9733271f6` | `ce3ba5ec...` | **MATCH** |
| `formal.yaml` | `c16c1858e93ba2bc1f8cbcbf8a201a41e944f7a7f95c12bf484b36f6302e858d` | `c16c1858...` | **MATCH** |
| `signoff.yaml` | `7d47443ae1df49a8d5035101d6a48ef09badbacf0de594aa88371e133e0bbced` | `7d47443a...` | **MATCH** |

All **19/19 inputs** in the S4 manifest match the current files (same input set
as the prior review): `task_brief.md` `ec92b34e...`, S0 manifest `e13ccd2f...`,
`spec.md` `2138cf58...`, `regmap.yaml` `e472b32d...`, `model.py` `5701f3f3...`,
`open_questions.md` `98a3cc90...`, S1 manifest `780e7ed4...`, `architecture.md`
`625ea6a9...`, `decision.md` `eb22a317...`, `perf_model.py` `22e5d343...`,
S2 `grill.md` `30cd1e62...`, S2 manifest `2d525175...`, `microarch.md`
`41911c85...`, `fsm.md` `fbe54af7...`, `timing.md` `7401c9c3...`,
`coding_plan.md` `33c22dda...`, S3 `grill.md` `35092ca3...`, S3 manifest
`81e8bfb7...`, and `G2-review.md` `cd2a3c33...`.
The G1 gate record (`780e7ed4...` / review `10717d32...`) and the G2 gate record
(`81e8bfb7...` / review `cd2a3c33...`) still match the current S1/S3 manifests
and review files. No stale hash was found.

S4 evidence: `grill.md` = `fcfec6d1e4f890ec6b19d353273ab813795da82ad15de729a314d9b7a9c03a46`;
`evidence/check_plan.py` = `17697e6606e183451fdf17649d26e479bf9f130d1e82eaf59cce0cd569b91e6c`;
`evidence/plan_check.log` = `98e5da608256ec5597194bbe55c19b3c0e5a44c63e22f974b46555b7efef515e`.
The prescribed `make plan-check` regenerated `plan_check.log`; its SHA-256 is
recorded above so the human can detect post-review edits.

### 3. Independent counts

| Item | Independent count | Cross-check |
|---|---|---|
| Requirements `F-001..F-057` | 57 | every F mapped at least once; no unknown; no orphan |
| Verification features `VF` | 31 | every VF `must_pass: true` |
| Scenarios `VS` | 45 | every VS `must_pass: true`; every VS referenced by a VF |
| Functional coverpoints `VC` | 35 | 154 bins; every target `n of n`; every `must_close: true` |
| Cross coverpoints `CX` | 12 | 102 bins; every target `n of n`; every `must_close: true` |
| Formal properties `FP` | 30 | every FP `must_pass: true`; every FP referenced by a VF |
| Hard gates `HG` | 16 | every HG `must_pass: true`; every HG has owner/measurement/evidence |
| Grill questions `GQ-S4` | 28 | 28/28 `resolved`; 0 open; 0 waived |
| VS per-item evidence | 45 | every `VS-xxx` has `S6_tb/sim/results/VS-xxx.log` |
| FP per-item evidence | 30 | every `FP-xxx` has `S6_tb/formal/FP-xxx.log` |
| VF evidence links | 96 | sum of all VF evidence lists; no aggregate-only VF |

The counts match `vplan.yaml#counts`, `coverage.yaml#summary`,
`formal.yaml#counts`, `signoff.yaml#counts`, `evidence/plan_check.log`, the S4
manifest output descriptions, and the independent audit. No duplicate ID and no
unknown `F-xxx`, `VF-xxx`, `VS-xxx`, `VC-xxx`, `CX-xxx`, `FP-xxx`, or `HG-xxx`
was found.

### 4. Prior FAIL conditions: all resolved

| # | Prior condition | Disposition |
|---|---|---|
| 1 | Complete per-item evidence index; `VF-012` missing `FP-011/012` and `VS-018`; `VF-010` missing `VS-015`; `VF-013` missing `VS-021`; `VF-011` missing `FP-015`; aggregate summaries must not replace per-item logs | **Resolved.** Every VS has `VS-xxx.log`; every FP has `FP-xxx.log`; every VF evidence list contains all referenced VS/FP paths. `VF-012` contains all 9 items (`VS-012/017/018`, `FP-004/005/006/011/012/013`); `VF-010` includes `VS-015`; `VF-013` includes `VS-021`; `VF-011` includes `FP-015`. `evidence_policy` makes per-item logs authoritative and `full_summary.log`/`formal_summary.log` aggregate-only. |
| 2 | `FP-023` must prove first-edge release is blocked | **Resolved.** `FP-023` asserts `$rose(arst_ni) |-> ##1 (!rst_n && q1_q)` plus `##2 rst_n`, so a one-edge release has a counterexample; `VS-004` remains the exact-two-edge simulation evidence. |
| 3 | `FP-020` must prove `armed_q[i]` stickiness | **Resolved.** `FP-020` now contains `armed_q[i] |=> armed_q[i]` and its assumptions state that this proves stickiness without relying on `VS-034`/`VS-036`. |
| 4 | `FP-027` must assert `rresp` never uses SLVERR | **Resolved.** `FP-027` now asserts `rresp == 2'b00 || rresp == 2'b11` (and `rresp != 2'b01`), plus `bresp != 2'b01`; `VS-043` remains the directed cross-check. |
| 5 | `FP-026` must document reference-function independence and require `reference_functions_review.md` | **Resolved.** `formal.yaml#reference_function_policy` defines the spec/regmap source and forbids copying RTL decode; `FP-026` evidence, `VF-006` evidence, `HG-014`, and `HG-006` include `reference_functions_review.md`. |
| 6 | `FP-009` must document independent fire-to-handshake monitors | **Resolved.** `FP-009` assumptions forbid deriving the monitors from the accepted/response counters; its evidence, `VF-009` evidence, and `HG-006` include `monitor_independence_review.md`. |
| 7 | Formal budget must be consistent; downgrade human-approved; no silent property deletion | **Resolved.** Formal budget is 120 s/proof and 60 min/tier; full tier is 25 min simulation + 60 min formal + 10 min lint/synth = 95 min (`1 小时 35 分钟`); `R-006` and `formal.yaml#downgrade_policy` require G3/ACCEPT human approval and forbid silent deletion or aggregate substitution. |

### 5. Per-item evidence verification

The new evidence model is verified independently, not only by the checker:

- Every one of the 45 scenarios has an `evidence` list whose authoritative path
  is exactly `flow/tasks/AXI_LITE_REGFILE/S6_tb/sim/results/VS-xxx.log`.
- Every one of the 30 formal properties has an `evidence` list whose
  authoritative path is exactly `flow/tasks/AXI_LITE_REGFILE/S6_tb/formal/FP-xxx.log`.
- Every VF evidence list contains every `VS-xxx.log` and `FP-xxx.log` it
  references; no VF evidence list contains `full_summary.log` or
  `formal_summary.log` as a substitute. The 31 VF lists total **96** links.
- `VF-012` has exactly the 9 expected per-item paths; `GQ-S4-01` now states the
  same 9-item requirement and the current list matches it.
- `VF-010` includes `VS-015.log`; `VF-013` includes `VS-021.log`; `VF-011`
  includes `FP-015.log`.
- `FP-026` includes `reference_functions_review.md`; `FP-009` includes
  `monitor_independence_review.md`.

`check_plan.py` was inspected, not just trusted. It constructs the expected
`VS-xxx.log`/`FP-xxx.log` paths from the scenario/property IDs, requires each
scenario/property evidence list to contain its expected path, requires each VF
to include all referenced item paths, rejects aggregate summaries as per-item
evidence, rejects duplicates and paths outside the task tree, and checks the
`GQ-S4-01` tokens and budget strings. This is a real consistency check, not a
tautology; its PASS is independently reproduced by the 24-test audit. It does
not prove the semantic strength of `FP-020`/`FP-023`/`FP-027` or the independence
of the reference functions/monitors; those are covered by the independent audit
and the planned S6 review documents.

### 6. Formal quality after the fixes

The formal plan remains 30 properties: 27 `prove`, 3 `bmc` (`FP-016`, `FP-017`,
`FP-029`), depth 6..16, explicit mode/sby/reset/fallback/assumptions. The prior
weaknesses are fixed:

- `FP-020`: `armed_q[i] |=> armed_q[i]` proves stickiness; the third-edge,
  current-ff2, and high-through-reset properties remain.
- `FP-023`: `##1 (!rst_n && q1_q)` blocks first-edge release; `##2 rst_n`
  proves second-edge release; async assert property remains.
- `FP-027`: read responses are constrained to OKAY/DECERR, so `rresp` never uses
  SLVERR; write responses exclude `2'b01`.
- `FP-026`: reference functions are spec/regmap-derived and independently
  reviewed; the property no longer relies on an unexplained reference function.
- `FP-009`: the outstanding monitors must be independent fire-to-handshake
  monitors, not count differences.

No new overconstraint or hidden assumption was found. The environment
assumptions are the same standard AXI host-compliance/reset/free-input set; the
new text is a review requirement, not an additional formal assumption. No
pre-approved waiver or silent property deletion exists.

### 7. Coverage, signoff, and S4 hygiene

Coverage remains 35 functional coverpoints / 154 bins and 12 cross coverpoints /
102 bins, all `must_close: true`, no pre-approved waiver. Cross coverage still
includes AW/W order x BREADY, read/write concurrency x B/R order, B/R
backpressure, error x access, PROT x access, ENABLE x IRQ, W1C set/clear,
reset x pipeline stage, channel x T+1/T+2, wstrb x subword register, address
class x direction, and RAW x register class. The signoff hard gates remain 16
measurable gates with owners, criteria, measurements, and evidence. G3/ACCEPT
are explicitly human-only, and `gates.yaml` keeps both pending.

S4 contains only the four plan YAMLs, `grill.md`, `manifest.yaml`, and the
`evidence/` checker/log/Makefile; S5-S8 contain only `manifest.yaml`; no
`.sv`/`.v`/`.svh`/`.vh` file exists under the task. S4 manifest status is
`ready_for_review`, gate `G3`, `open_questions: []`, `blockers: []`; G3 has null
manifest/review hashes. The 28 grill questions are all resolved; `GQ-S4-01`
matches the `VF-012` evidence list, and `GQ-S4-10` matches the 120 s/proof /
60 min formal budget.

### 8. Remaining observations (non-blocking)

| Observation | Disposition |
|---|---|
| `FP-002` and `FP-003` both assert the per-channel READY equations; `FP-003` does not add a separate cutpoint proof of no-VALID dependence. | Redundant but falsifiable; non-blocking. The no-VALID claim is encoded by the reference functions. |
| `HG-011`/`HG-012`/`HG-013` evidence lists are subsets of their `measurement` items (e.g. `HG-011` cites `VS-012/018`, `FP-005/006` but not every listed FP). | The per-item `FP-xxx.log`/`VS-xxx.log` paths exist in the VF/FP evidence; S8 should use the per-item index, not the HG subset. Non-blocking. |
| `GQ-S4-20` still describes `FP-020` as "分三条" although the property now has four assertions including stickiness. | Documentation nit; update the grill wording for consistency. Non-blocking. |
| `reference_functions_review.md` and `monitor_independence_review.md` are planned S6 documents. | They must be produced and reviewed in S6/S8; the paths and owners are planned. This is a future evidence check, not a G3 gap. |
| `FP-026`/`FP-009` review documents depend on S6 discipline; if S6 copies RTL decode or derives monitors from counters, the properties become tautological. | The plan forbids this and requires the review documents; S6/S8 must enforce it. Non-blocking at G3, high-priority at S6/S8. |

### 9. Top three risks

1. **S5/S6 must preserve the frozen RTL structure and formal observation
   points.** The formal harness references internal signals (`wr_busy_q`,
   `bvalid_d1_q`, `armed_q`, `ff2_q`, `q1_q`, etc.); S5/S6 may rename them only
   with equivalent observation points, and must not weaken the properties.
2. **Reference-function and monitor independence is a review gate, not a
   property proof.** If `f_wr_resp`/`f_rd_data`/`f_rd_resp` are copied from RTL
   decode, or the outstanding monitors are derived from the counters, `FP-026`
   or `FP-009` can become tautological. S6 must produce the two review documents
   and S8 must audit them.
3. **Formal time budget has no slack.** 30 proofs x 120 s = 60 min exactly; the
   full tier is 25 + 60 + 10 = 95 min. Any proof over 120 s triggers the
   human-approved downgrade path; no silent deletion or aggregate pass is
   allowed.

### 10. Recommendation

**Recommendation: PASS**

The revised S4 resolves all prior FAIL conditions: the per-item evidence index
is complete (45 VS, 30 FP, 96 VF links), `VF-012` matches `GQ-S4-01`, the formal
properties now prove armed stickiness, first-edge reset blocking, and
OKAY/DECERR-only read responses, the reference-function and monitor-independence
policies are documented, and the formal/full-tier budgets are consistent. The
counts remain exact, no RTL/TB was written in S4, no waiver is pre-approved, and
no new overconstraint was introduced. The remaining observations are
non-blocking review/documentation items for S6/S8. The human still owns the G3
decision.

## Conditions for human approval

The human approver should record the following before or with the G3 gate:

1. **Per-item evidence policy.** Confirm that S6/S8 will treat `VS-xxx.log` and
   `FP-xxx.log` as the authoritative per-item evidence, and that
   `full_summary.log`/`formal_summary.log` are only aggregate indexes.
2. **Formal fixes.** Confirm `FP-020` armed stickiness, `FP-023` first-edge
   blocking, `FP-027` OKAY/DECERR-only read responses, and the `FP-026`/`FP-009`
   reference-function/monitor-independence review documents are accepted.
3. **Budget and downgrade.** Confirm the 120 s/proof, 60 min formal tier, and
   95 min full tier are acceptable; any proof over 120 s requires a
   human-approved downgrade with residual risk, never silent property deletion.
4. **Residual risks and waivers.** Confirm R-001..R-006 are acceptable and that
   no waiver is pre-approved; any coverage/formal waiver must be recorded with
   owner, reason, impact, and review point.
5. **Hashes.** Confirm the reviewed S4 manifest
   `6513a67c...` and outputs `9191...`/`ce3b...`/`c16c...`/`7d47...` match the
   gate record. If any S4 file changes, regenerate this review.

Approval command (human only):

```bash
python3 -m rtlctl gate AXI_LITE_REGFILE G3 --by "<human reviewer>" \
  --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/G3-review.md"
```

**Final report SHA-256** (computed over all report bytes preceding this line): `0d9f7bb9ec7ff8e9bf33df303ab07e9ff0898ba5487ae09e4136686138b6ff4f`
