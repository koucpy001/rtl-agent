# G2 review report: AXI_LITE_REGFILE

| Field | Value |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Gate | `G2` |
| Stage | `S3_microarch` |
| Generated | `2026-12-11T03:03:25+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/AXI_LITE_REGFILE/reviews/G2-review.md` |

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
| evidence paths present | PASS | 4 path(s) checked |

## Open questions and waivers

None unresolved.

## Blockers

None open.

## Evidence files

| Evidence | Exists |
|---|---|
| `grill.md` | yes |
| `microarch.md` | yes |
| `timing.md` | yes |
| `coding_plan.md` | yes |

## Human approval

```bash
python -m rtlctl gate AXI_LITE_REGFILE G2 --by "<reviewer>" --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/G2-review.md"
```

This report is evidence, not approval. The gate command is human-only.

---

## Independent reviewer findings

Reviewer: independent gate reviewer (subagent). This review was read-only for the
S0-S3 design artifacts. No `rtlctl gate`, `rtlctl stage`, or `rtlctl report`
command was run. The only reviewer-owned writes are this report and the audit
helper `reviews/g2_independent_audit_test.py`, both under `reviews/`. No S0, S1,
S2, S3, `task.yaml`, `gates.yaml`, RTL, TB, spec, or microarchitecture file was
edited. G2 remains `pending`.

### 1. Commands executed and results

| # | Command | Independent result |
|---|---|---|
| 1 | `python3 -m rtlctl review AXI_LITE_REGFILE G2` | Wrote `reviews/G2-review.md`; deterministic recommendation **PASS**. Generated `2026-12-11T03:03:25+00:00`; the deterministic section is unchanged apart from this append. |
| 2 | `python3 -m rtlctl validate AXI_LITE_REGFILE` | `AXI_LITE_REGFILE: contract valid` (run before and after the audit helper was added; still valid). |
| 3 | `python3 -m rtlctl status AXI_LITE_REGFILE` | S0/S1/S2 `approved`; S3 `ready_for_review` (G2); S4-S8 `draft`; G1 `approved`; G2/G3/ACCEPT `pending`; q=0 and b=0 for every stage. |
| 4 | `python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews -p 'g2_independent_audit_test.py' -v` | **33/33 tests pass.** Covers hashes, manifest state, F-001..F-057 traceability, FSM transitions, READY equations, pulse/no-alias, busy/T+3, timing numbers, no RTL/TB, and a cycle/control model for off-by-one, read-after-write, W1C set-wins, per-bit arming, reset, and throughput. |
| 5 | `sha256sum` of S3 outputs/inputs and the G1 review | All manifest-recorded hashes match; the current G1 report hash matches `gates.yaml`. See §2. |

### 2. Hash audit

| Artifact | SHA-256 | Manifest record | Result |
|---|---|---|---|
| `S3_microarch/manifest.yaml` | `336985444059aa4ee3ce42ad3b9cc338fca18401902fcdf3c78434962bfc4c5b` | reviewed manifest (not self-hashed) | current revision |
| `S3_microarch/microarch.md` | `41911c85b8e8b3e0cb96bfdb6a23bbd0bd616c399e387c360a41355d507b33e2` | output | **MATCH** |
| `S3_microarch/fsm.md` | `fbe54af7de5fc605bc74fb20de6a64ba444cc40182b608254495b550d7814be8` | output | **MATCH** |
| `S3_microarch/timing.md` | `7401c9c3db11859611658879b0f123bb4601e4ee05fa49861e40f22af8e919d0` | output | **MATCH** |
| `S3_microarch/coding_plan.md` | `33c22ddacf450fff08dd1ecbeabd4b6542bc948e922a25feb8e5da71ab368da3` | output | **MATCH** |
| `S3_microarch/grill.md` | `35092ca392766f9c568465489b5a5b76ed656966f09b0daa0c343cbe51ec61f8` | evidence only (no manifest hash) | current revision |
| `S1_spec/spec.md` | `2138cf589c05a3954b931e6324c68352659e68bd0bdd4d532b9bc0e3e843d4bf` | input | **MATCH** |
| `S1_spec/regmap.yaml` | `e472b32db6d13bb2b7e26fd35307a65509d8dcee892a0888cdae02e1c851e27e` | input | **MATCH** |
| `S1_spec/model.py` | `5701f3f30456a8de934ea576efdddbd3ca83dd506ab2a89ac13d766f6cb9b6d0` | input | **MATCH** |
| `S1_spec/open_questions.md` | `98a3cc906c4d732be95d9ef80088a3bdad3dfdd0e4d10853582449d7083ba2cf` | input | **MATCH** |
| `S2_arch/architecture.md` | `625ea6a930d6e2d190df133cdb7bced5a7991118a5aed1bb980f7dee05f32ce0` | input | **MATCH** |
| `S2_arch/decision.md` | `eb22a317f1e0f3a0abc0535c2d2516e18fd65cdbc2fdba15ad05e02876efbe56` | input | **MATCH** |
| `reviews/G1-review.md` | `10717d32ce8ca5807a3757c328051c9df633e0d77f71139533b20e24b5c5cc68` | `gates.yaml` G1 `review_sha256` | **MATCH** (the 2-cycle G1 approval is tied to the current report) |

The S3 `grill.md` and the reviewer audit helper are evidence, not manifest
outputs. Their hashes are recorded here so the human can detect a post-review
edit. If any S3 output or input changes before `rtlctl gate`, regenerate this
report; the gate must record the final S3 manifest and review-report hashes.
G2 itself is `pending` with null manifest/review hashes, as expected.

### 3. Contract verification

| Contract point | Verification | Result |
|---|---|---|
| Interface freeze since G1 | `microarch.md` §5.1 top table is the same 23-port AXI4-Lite set with the same directions/widths as `spec.md` F-001 and S2 §8.1; no ID/burst/QoS/Region ports; `awprot`/`arprot` only sink. | **PASS** |
| Register/error freeze since G1 | `microarch.md` §6.3/§6.4/§6.5 and §8 match `regmap.yaml`: 8 word-aligned offsets, 3 RO / 4 RW / 1 W1C, DECERR priority, SLVERR on RO write, zero errors/no aliasing, constants `ID=0x4158_494C` / `VERSION=0x0001_0000`. | **PASS** |
| S2 option-B boundary | `microarch.md` §1.1/§3 and `coding_plan.md` §1 keep `axi_lite_slave` + `reg_block` + `sync2_ff #(4)` + `reset_sync` + wiring-only top; no module-boundary drift from the approved S2. | **PASS** |
| Write timing | Later AW/W handshake T → side effect T; `bresp_d1_q` captured T and `bvalid_d1_q` one-cycle at T+1; `bresp_q`/`bvalid_q` loaded at T+1; BVALID T+2; B handshake T+2 when BREADY=1; next write T+3. | **PASS** |
| Read timing | AR T → `araddr_q` T; `rvalid_s1_q` one-cycle at T+1; `rd_valid` only T+1; `rd_addr=araddr_q`; `rdata_s1`/`rresp_s1` combinational T+1; `rdata_q`/`rresp_q`/`rvalid_q` loaded T+1; RVALID T+2; R handshake T+2 when RREADY=1; next read T+3. | **PASS** |
| Same-edge read-after-write | `microarch.md` §10/§6.5 and `fsm.md` §5.3 keep the read mux independent of `wr_valid`/`wr_data`/`wr_strb`; T write/W1C/IRQ set is visible to the T+1 sample; T+1 write/W1C/IRQ set is pre-edge; STATUS follows the same T/T+1 rule. | **PASS** |
| READY equations per channel | `awready = rst_ni & ~aw_pending_q & ~wr_busy_q`; `wready = rst_ni & ~w_pending_q & ~wr_busy_q`; `arready = rst_ni & ~rd_busy_q`. Both documents explicitly reject the literal both-pending shorthand that would deadlock AW-first/W-first. | **PASS** |
| Pulse / no alias | `bvalid_d1_q <= wr_valid` and `rvalid_s1_q <= ar_hs` every clock; one-cycle only; `bvalid`/`rvalid` driven only by `bvalid_q`/`rvalid_q`; no `bvalid_d1_q`/`rvalid_s1_q` alias to top. | **PASS** |
| Busy / 1 outstanding / T+3 | `wr_busy_q <= wr_valid \| (wr_busy_q & ~b_hs)`; `rd_busy_q <= ar_hs \| (rd_busy_q & ~r_hs)`; READY=0 at T+1/T+2; next request T+3; no second same-channel request; B/R backpressure holds VALID/payload and busy. | **PASS** |
| FSM coverage | `fsm.md` has the 5 legal write states (`W_IDLE`, `W_AW_PENDING`, `W_W_PENDING`, `W_B_DELAY`, `W_B_PENDING`) and 3 read states (`R_IDLE`, `R_SAMPLE`, `R_PENDING`); transition table covers same-cycle AW+W, AW-first, W-first, B/R backpressure, reset, illegal-state recovery, and the unreachable combinations. | **PASS** |
| F-001..F-057 traceability | `microarch.md` §13 has 57 rows, one per `F-xxx`, each with a module and at least one verification hook; all referenced `VH-*` hooks are defined in `coding_plan.md` §5; no orphan. | **PASS** |
| Grill substance | `grill.md` has 24 `GQ-S3-*` questions, all resolved, covering flags vs FSM, 2-cycle off-by-one, one-cycle pulse/no alias, same-cycle AW+W, AW-first/W-first, T+1 read sample, read-after-write T/T+1, W1C set-wins, per-bit arming, busy coverage, T+3, pipeline reset, throughput loss, READY pending selection, unused PROT, lint/synth, and formal hooks. | **PASS** |
| Timing estimate discipline | `timing.md` records the `araddr_q`→decode→8:1 mux→`rdata_s1` path, W1C/set, write response, B/R output stage, READY, and reset; numbers are labeled pre-synthesis estimates (±30%) with a 100 MHz illustrative sanity check, not STA closure; no hard frequency/area target. | **PASS** |
| No RTL/TB/SVA/formal scripts | `S3_microarch/` contains only the six declared docs/manifest; `S5_rtl/` and `S6_tb/` contain only `manifest.yaml`; no `rtl/` tree exists yet. S3 did not write implementation or verification code. | **PASS** |
| Open items / blockers | S3 manifest `open_questions: []`, `blockers: []`; G2 `pending`; no waiver or unresolved question bypassing the human gate. | **PASS** |

### 4. Independent cycle/control model results

The audit helper contains an independent Python cycle model of the S3 equations
(not RTL; no RTL exists). It uses the exact `awready`/`wready`/`arready`,
`wr_valid`, busy, pulse, output-stage, read mux, W1C/set-wins, and arming
equations. Results:

| Scenario | Independent result |
|---|---|
| Same-cycle AW+W | Side effect at T; `bvalid_d1_q` high only at T+1; BVALID high at T+2; B handshake at T+2 with BREADY=1; busy clears; READY high at T+3; exactly one B. |
| AW-first | AW captured; W later fires at T+k; side effect at T+k; BVALID at T+k+2; next request T+k+3. |
| W-first | Symmetric to AW-first; captured W data used; BVALID at T+k+2. |
| B backpressure | BVALID stays high and BRESP stable while BREADY=0; busy stays 1; READY stays 0; after the B handshake READY returns one cycle later; exactly one B. |
| Read T/T+1/T+2 | `araddr_q` captured at T; `rd_valid` only at T+1; `rvalid` high at T+2; R handshake at T+2 with RREADY=1; READY high at T+3; exactly one R. |
| R backpressure | RVALID/RDATA/RRESP stable while RREADY=0; busy stays 1; after the R handshake READY returns one cycle later. |
| Read-after-write at T | A same-edge T write is visible to the T+1 read sample and to the T+2 RVALID data. |
| Read-after-write at T+1 | A T+1 write is pre-edge: the T read returns the old value. |
| W1C set-wins | Same-edge W1C clear + synchronized set leaves the bit at 1 (`(status & ~clear) \| rising`). |
| W1C/IRQ/STATUS visibility | T W1C/IRQ set visible at T+1; T+1 W1C/IRQ set pre-edge; CTRL→STATUS and IRQ_ENABLE→STATUS follow T/T+1. |
| Pulse width | `bvalid_d1_q`/`rvalid_s1_q` high for exactly one cycle; BVALID/RVALID high only at T+2; no T+3 re-assert. |
| One outstanding | A second same-channel AW/W/AR is not accepted while busy; READY is 0 at T+1/T+2 and returns at T+3. |
| Throughput | 300 back-to-back cycles: about 100 writes and 100 reads per channel; combined 1W+1R about 100 each, consistent with 0.333 per channel and 0.667 aggregate. |
| Reset | Mid-transaction reset clears pending/busy/stage-1/output; no stale B/R; a retry after reset succeeds. |
| Per-bit arming | A bit held high through reset stays unarmed and does not block other bits; it arms after its synchronized input is observed low and sets on a later 0→1. |
| Errors/registers | RO write SLVERR with no side effect; unaligned/unmapped DECERR with `rdata=0` and no side effect; byte strobes, CTRL/IRQ_ENABLE lane 0, ID/VERSION constants, and STATUS composition behave as specified. |

The model is an implementation of the frozen equations, not the eventual RTL.
It proves the S3 equations are internally consistent and produce the stated
T/T+1/T+2/T+3 contract; S5/S6 must still prove the RTL matches these equations.

### 5. Off-by-one findings

No off-by-one was found in the frozen S3 contract. The exact sequence is:

- Write: T = later AW/W handshake edge; side effect at T; `bvalid_d1_q=1` in the
  T+1 cycle and cleared at the T+1 edge; `bresp_q`/`bvalid_q` loaded at T+1;
  BVALID=1 in the T+2 cycle; B handshake at the T+2 edge when BREADY=1;
  `wr_busy_q` clears at T+2; READY=1 in the T+3 cycle.
- Read: T = AR handshake edge; `araddr_q` captured at T; `rvalid_s1_q=1` in the
  T+1 cycle and cleared at the T+1 edge; `rd_valid=1` only in T+1;
  `rdata_s1`/`rresp_s1` are combinational in T+1; `rdata_q`/`rresp_q`/
  `rvalid_q` loaded at T+1; RVALID=1 in the T+2 cycle; R handshake at the T+2
  edge when RREADY=1; `rd_busy_q` clears at T+2; READY=1 in the T+3 cycle.
- `bvalid_d1_q`/`rvalid_s1_q` are one-cycle pulses, not held flops; no
  T+3 re-assert. `bvalid`/`rvalid` are output flops only.
- Read-after-write: T writes/W1C/IRQ set are visible to the T+1 sample; T+1
  writes/W1C/IRQ set are pre-edge. The read mux has no write-request bypass.
- W1C set-wins: `(status & ~clear) | rising` returns 1 when set=1 and clear=1
  for the same bit; the wrong clear-priority order is explicitly rejected.

### 6. Non-blocking observations

| ID | Finding | Disposition |
|---|---|---|
| OBS-01 | The illegal `bvalid_d1_q & bvalid_q` recovery reloads `bvalid_q` while `wr_busy_q` can clear on the same B handshake, so READY can rise one cycle before the retained BVALID is consumed. This state is unreachable from reset with a compliant master and is fault-injection only; `fsm.md` §7.2 already says BVALID may be held one extra cycle, but the "B 握手后 bvalid_q 清 0" wording is not exact for this race. | Non-blocking for G2. S4/S6 should add an illegal-state/recovery assertion or explicitly waive fault-injection behavior; S5 must not add detection logic that changes legal behavior. |
| OBS-02 | S3 `wr_valid` is `(aw_pending \| aw_hs) & (w_pending \| w_hs) & ~wr_busy & wr_ready`; S2 §8.6 wrote `(aw_pending & w_hs) \| (w_pending & aw_hs) \| (aw_hs & w_hs)`. In legal states A1 (`!(aw_pending && w_pending)`) makes them equivalent; in the unreachable both-pending state S3 fires a drain write while S2's equation would not. | Non-blocking; S3 deliberately documents the drain in `fsm.md` §7.2. Confirm this illegal-state policy is acceptable. |
| OBS-03 | `microarch.md` header says `Version 3` while the S3 manifest is `version: 4`; the S3 manifest `inputs` does not list `S2_arch/grill.md` although `microarch.md` lists it as an input. | Metadata nit; hashes identify the reviewed revision. Correct in a future edit if desired. |
| OBS-04 | `rd_ready` and `rd_valid` are intentionally unused in `reg_block`/`axi_lite_slave` (lint sinks); `rd_data` is always combinational from `rd_addr=araddr_q` and the output stage samples it when `rvalid_s1_q=1`. | Non-blocking but important: S4/S6 must assert the internal T+1 sample path (`VH-AXI-06/07/08`); S5 must keep the sink out of the data path and waive only the documented unused signals. |
| OBS-05 | The S3 grill is a self-grill by the microarchitect. | The human G2 decision is the independent confirmation; read the grill hash `35092ca...`. |
| OBS-06 | `irq_o` is `rst_ni && \|(status & enable)`, textually different from the F-043 formula without `rst_ni`. | Consistent with F-005/F-052 reset behavior; documented in grill GQ-S3-11. Confirm the reset gating is intended. |

### 7. Top three risks

1. **RTL off-by-one in S5.** The frozen equations are precise, but the eventual
   RTL could still hold or alias `bvalid_d1_q`/`rvalid_s1_q`, load the output
   stage one cycle early/late, or mis-time the T+1 read sample. S4/S6 must
   assert the exact pulse/no-alias and T/T+1/T+2 properties, not just
   functional values.
2. **Read-after-write sample-edge drift.** The read mux must remain independent
   of `wr_valid`/`wr_data`/`wr_strb`, and the T+1 sample must be pre-edge for a
   T+1 write. S4/S6 must cover normal registers plus W1C, IRQ set, and STATUS;
   S5 must not add a combinational write bypass to "help" the read path.
3. **Illegal-state, PROT, and lint corners.** The illegal pulse+output
   recovery, the intentionally unused `rd_ready`/`rd_valid`, and the PROT
   sinks need explicit S4/S6 assertions and precise lint waivers. The self-grill
   means the human G2 decision is the independent check.

### 8. Recommendation

**Recommendation: PASS** — the revised S3 microarchitecture implements the
re-approved 2-cycle G1 contract and the approved S2 option-B boundary: write
side effect T, stage-1 at T, T+2 BVALID/B handshake, T+3 next write; read
address T, T+1 data sample, T+2 RVALID/R handshake, T+3 next read; T
write/W1C/IRQ visible at T+1, T+1 updates pre-edge; per-channel READY, one
outstanding, one-cycle pulses with no alias; 5 write/3 read states with
transitions, backpressure, reset, and illegal-state recovery; full F-001..F-057
traceability; 24/24 grill questions resolved; no RTL/TB written. All 33
independent checks pass and every manifest/input hash matches. The human still
owns the G2 decision and must confirm the conditions below; this report is
evidence, not approval.

### Reviewer notes

- The deterministic report was generated first and left unchanged except for
  this append. The top-level recommendation remains **PASS**; the independent
  checks support it. It was not changed to FAIL.
- The audit helper is reviewer-owned under `reviews/`; it is not a design
  artifact and is not in any manifest. The 33-test run is reproducible with the
  command in §1.
- No RTL, TB, spec, microarch, `task.yaml`, or `gates.yaml` file was edited. No
  `rtlctl gate` command was run. G2 remains `pending`.
- The S3 grill is a self-grill; the human G2 decision is the independent
  confirmation. The reviewed grill hash is `35092ca...`.
- `reviews/g2_control_model_test.py` is a pre-existing stale helper from an
  earlier G2 attempt. It models the old 1-cycle variant (`bvalid` as the busy
  flag, `rd_valid` at T, `rdata_q` loaded at T) and is **not** used by this
  review. The authoritative independent model is
  `reviews/g2_independent_audit_test.py`, which implements the revised
  2-cycle equations. Do not cite the stale helper as evidence for G2.
- If any S3 output/input, `gates.yaml`, or `task.yaml` changes, regenerate this
  report and re-run the audit helper before approval.

## Conditions for human approval

The human approver should explicitly decide and record the following before or
with the G2 gate. This report is evidence, not approval.

1. **Interface freeze.** Confirm the 23-port AXI4-Lite top: 12-bit byte address,
   32-bit data, 4-bit strobe, `awprot`/`arprot` ignored, `irq_src_i[3:0]`
   asynchronous, `irq_o` combinational, no ID/burst/QoS/Region. The S3 table is
   identical to G1 F-001 and S2 §8.1.
2. **Write 2-cycle contract.** Confirm side effect at the later AW/W handshake
   T; `bresp_d1_q` captured at T; `bvalid_d1_q` one-cycle at T+1; `bresp_q`/
   `bvalid_q` loaded at T+1; BVALID T+2; B handshake T+2 when BREADY=1; next
   write T+3; `bresp` stable until BREADY; no extra wait states.
3. **Read 2-cycle contract.** Confirm AR T captures `araddr_q`; `rvalid_s1_q`
   one-cycle at T+1; `rd_valid` only T+1; `rdata_s1`/`rresp_s1` combinational
   T+1; `rdata_q`/`rresp_q`/`rvalid_q` loaded at T+1; RVALID T+2; R handshake
   T+2 when RREADY=1; next read T+3; `rdata`/`rresp` stable until RREADY.
4. **Same-edge read-after-write.** Confirm T write/W1C/IRQ set visible to the
   T+1 sample; T+1 write/W1C/IRQ set pre-edge; STATUS follows the T/T+1 rule;
   the read mux depends only on `rd_addr=araddr_q` and current register state.
5. **READY equations.** Confirm they are per-channel:
   `awready = rst_ni & ~aw_pending_q & ~wr_busy_q`;
   `wready = rst_ni & ~w_pending_q & ~wr_busy_q`;
   `arready = rst_ni & ~rd_busy_q`. Do not implement the literal
   `~aw_pending & ~w_pending` shorthand in both READY paths; it would deadlock
   AW-first/W-first.
6. **Pulse / no alias.** Confirm `bvalid_d1_q`/`rvalid_s1_q` are one-cycle
   pulses, not held; `bvalid`/`rvalid` come only from `bvalid_q`/`rvalid_q`;
   BVALID/RVALID are 0 at T+1, 1 at T+2, and do not re-assert at T+3.
7. **Busy / 1 outstanding / T+3.** Confirm `wr_busy_q`/`rd_busy_q` cover T
   through the B/R handshake; READY is 0 at T+1/T+2; the next same-channel
   request is accepted no earlier than T+3; B/R backpressure holds VALID and
   payload; no second same-channel outstanding.
8. **FSM / illegal states.** Confirm the 5 write states (`W_IDLE`,
   `W_AW_PENDING`, `W_W_PENDING`, `W_B_DELAY`, `W_B_PENDING`) and 3 read states
   (`R_IDLE`, `R_SAMPLE`, `R_PENDING`); same-cycle AW+W, AW-first, W-first,
   B/R backpressure, reset, and illegal-state recovery are documented; the
   illegal pulse+output and both-pending differences in OBS-01/OBS-02 are
   acceptable.
9. **Traceability / grill.** Confirm all `F-001`..`F-057` map to a module and at
   least one `VH-*` hook; all hooks are defined in `coding_plan.md` §5; the
   grill has 24/24 resolved questions. The grill is a self-grill; G2 is the
   independent human confirmation.
10. **Timing estimates.** Confirm `timing.md` is a pre-synthesis estimate
    (±30%, 100 MHz illustrative only), not STA closure; there is no hard
    frequency/area target; S5/S8 must run the real lint/synth/STA if a target
    appears, and any third pipeline stage would require a return to G1.
11. **No pre-G2 implementation.** Confirm S3 contains only the six declared
    docs/manifest; S4-S8 remain draft; S5/S6 contain no RTL/TB. The
    reviewer-owned `reviews/g2_independent_audit_test.py` is not a design
    artifact.
12. **Hashes.** Confirm the reviewed S3 manifest
    `336985444059aa4ee3ce42ad3b9cc338fca18401902fcdf3c78434962bfc4c5b`,
    outputs `41911c85...`/`fbe54af7...`/`7401c9c3...`/`33c22dda...`, inputs
    `2138cf58...`/`e472b32d...`/`5701f3f3...`/`98a3cc90...`/`625ea6a9...`/
    `eb22a317...`, and the current G1 review hash `10717d32...` match
    `gates.yaml`. If any reviewed file changes, regenerate this report.
13. **Non-blocking observations.** Decide whether OBS-01 (illegal pulse+output
    recovery can raise READY one cycle before the retained BVALID is consumed),
    OBS-02 (S3 `wr_valid` differs from the S2 equation only in the unreachable
    both-pending state), OBS-03 (metadata nits), OBS-04 (unused `rd_ready`/
    `rd_valid`), OBS-05 (self-grill), and OBS-06 (`irq_o` reset gating) are
    acceptable or require an S3 change before approval. If S3 changes, the
    hashes and this report must be regenerated.

Approval command (human only):

```bash
python3 -m rtlctl gate AXI_LITE_REGFILE G2 --by "<human reviewer>" \
  --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/G2-review.md"
```

This report is evidence, not approval. The gate command is human-only.

**Final report SHA-256** (computed over all report bytes preceding this line): `c9b0ef52db53c3e80f35310e04e0657bebd6ff2d3699dd79949b2aa59ad29761`
