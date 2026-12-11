# AXI_LITE_REGFILE formal harness (S6 Phase 3)

This directory implements the 30 formal properties from
`../S4_vplan/formal.yaml`.  All 30 are must-pass; the final run is 30/30 PASS
with `smtbmc` in the modes/depths fixed by the plan.

## Toolflow

The installed Yosys 0.71 native frontend rejects the concurrent SVA used by the
plan, and the accepted project pattern (`SPI_MASTER_VLG/S6_tb/formal`) is a
probe-instrumented real-RTL flow.  The flow is:

1. `gen_top.ys` flattens `axi_lite_regfile` and promotes the observation points
   required by `formal.yaml` to outputs of the flattened DUT.
2. `gen_formal_harness.py` reads the resulting `probe_dut.json` port list and
   emits `formal_axi_lite_regfile_top.sv`.  The wrapper instantiates the real
   flattened RTL (`u_dut`), adds the boot/reset environment, the AXI VALID
   stability assumptions, the spec-derived helper signals, the reference
   functions and the `ref_*`/`wr_effect_data` outputs.
3. `gen_props.py` emits one property module per FP into
   `axi_lite_regfile_props.sv`.  Each property is an immediate `assert`/`cover`
   inside `always_ff @(posedge aclk)`; `$past` is replaced by explicit
   previous-cycle registers guarded by `past_valid` (or by reset-aware guards).
4. `gen_sby.py` writes one `FP-xxx.sby` per property with the exact mode, depth
   and `smtbmc` engine from `formal.yaml`.
5. `run_formal.py` runs the selected proofs with a hard 120 s per-proof timeout
   (enforced with `subprocess.run(timeout=120)`; this sby has no CLI timeout),
   preserves each sby work directory, and writes `formal_summary.log`.

The property code and the reference functions are generated from the probe JSON
so the wrapper port list cannot drift from the elaborated DUT.  Hand edits belong
in `gen_formal_harness.py` / `gen_props.py`, followed by regeneration.

## Commands

```sh
cd flow/tasks/AXI_LITE_REGFILE/S6_tb/formal
python3 gen_formal_harness.py --json probe_dut.json --out formal_axi_lite_regfile_top.sv
python3 gen_props.py --json probe_dut.json --out axi_lite_regfile_props.sv
python3 gen_sby.py --out .
python3 verify_formal_plan.py
python3 run_formal.py --pilot    # FP-001/004/005/006/011/012/013/023
python3 run_formal.py --all
```

The pilot and full runs used the same source tree.  `formal_summary.log` records
the per-FP status, elapsed time, total wall time and tool versions; the
per-FP `FP-xxx.log` files are the authoritative evidence.

## Reset and assumption policy

* `aresetn` is assumed low for the first three `aclk` edges, then free.  The
  release path itself is the FP-023 target and is not assumed.
* AWVALID/WVALID/ARVALID are assumed low while `aresetn` is low, and the AXI
  VALID/payload stability rule is assumed while VALID is high and READY is low.
  There is no assumption on AW-vs-W or B-vs-R order; BREADY/RREADY are free.
* Properties with `disable iff (!rst_n)` are guarded by `rst_n_o`.  Reset-window
  properties (FP-001/013/022/023/028) are checked while reset is asserted.
* No `$past` is used in the emitted properties.  History is explicit registers
  with first-cycle guards; monitors are cleared when reset is asserted so the
  first post-reset cycle has no stale pre-reset history.
* FP-003 is the documented cutpoint proof: free cutpoint state variables are
  assumed equal to the RTL state at the same cycle, and the READY functions
  depend only on that state (no VALID argument).  This is an abstraction of the
  same-cycle state, not an assumption of the READY conclusion.

## Bring-up fixes recorded during Phase 3

The first bring-up run exposed harness issues only; no RTL was edited.

* `smtbmc` prove returned `UNKNOWN` for the one-cycle FP-004 because the
  property is not inductive by itself.  The fix is auxiliary *assertions* (not
  assumptions) that the stage-1 pulse and output response hold the channel busy
  and cannot overlap; the same strengthening is used in FP-007/008/009/010/014/
  028.  The engine remains `smtbmc` as required by the plan.
* The FP-028 property module referenced `rvalid` without declaring/connecting
  the observation.  Verilog created a free implicit wire, producing a false
  basecase counterexample.  `gen_props.py` now auto-adds every DUT output
  referenced by the property code to the observation list.
* FP-020 used the reg_block `ff2_q` (previous synchronized value) where the
  plan's arming rule means the current second-stage value (`irq_ff2_o`).  The
  property was corrected and history monitors are reset on `!rst_n_o`.
* FP-021 history monitors are reset on `!rst_n_o`; otherwise the first
  post-reset cycle compared a fresh synchronizer output against a value sampled
  during reset.
* FP-023 emulates SVA `disable iff (!arst_ni)` with a continuous-high guard so
  a mid-window asynchronous reset cannot leave a stale `$rose` obligation.
* FP-026 and FP-016/017 reference functions were decoupled from RTL
  combinational outputs: `f_rd_data` computes the STATUS IRQ bit from
  `irq_status & irq_enable`, and `f_wr_effect` uses a spec-derived
  `irq_rising_ref` rather than `irq_rising_o`.  See
  `reference_functions_review.md`.

## Evidence and residual risks

Evidence: `formal_summary.log` (aggregate index), `FP-001.log`..`FP-030.log`
(per-proof console), and `plan_match.log` (mode/depth/engine check against
`formal.yaml`).  A failing proof keeps its `FP-xxx/engine_0/` directory with the
counterexample VCD; the green run has no counterexample traces.

Known limitations, none of which weakens a must-pass property:

* `wr_decode_onehot` in the wrapper is `8'b1 << wr_addr_o[4:2]`, so the FP-025
  `$onehot0` check is structural.  The substantive non-aliasing checks are the
  two range implications (`wr_addr[11:5]!=0 || wr_addr[1:0]!=0 -> !wr_mapped`,
  and the read analogue), which are not tautological.
* The FP-030 `state` helper includes the derived `irq_o` bit in addition to the
  five registers named in the plan.  This only strengthens the stable set; the
  five-register set is a subset.
* The consolidated `axi_lite_regfile_cover.sv` is a readable checklist; the
  active covers are the per-FP `cover` statements in the property modules, which
  are compiled in every proof.  The formal tier is a proof tier, not a separate
  cover-mode regression.
* The full formal tier completed in 22.3 s wall time, well inside the 60 min
  budget and the 120 s per-proof limit; no proof timed out.
