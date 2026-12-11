# Monitor and assumption independence review

Status: PASS for the 30 plan properties.  This review covers the fire-to-
handshake monitor, the per-property history monitors, the auxiliary invariants
used to make the k-induction proofs close, and every `assume` in the formal
environment.

## 1. Independent outstanding monitor (FP-009/010/028)

`formal_outstanding_monitor` is emitted once at the top of
`axi_lite_regfile_props.sv` (generated lines 18-39):

```systemverilog
always_ff @(posedge aclk) begin
  if (!rst_n) begin
    wr_out <= 1'b0;
    rd_out <= 1'b0;
  end else begin
    if (wr_fire) wr_out <= 1'b1;
    else if (b_hs) wr_out <= 1'b0;
    if (ar_hs) rd_out <= 1'b1;
    else if (r_hs) rd_out <= 1'b0;
  end
end
```

It is driven only by the public event inputs:

* `wr_fire` = `wr_fire_t` (the internal same-cycle write request; the plan's
  write-accepted event),
* `b_hs`/`r_hs` = the B/R handshakes,
* `ar_hs` = the AR handshake.

It does not read `b_acc`/`b_cnt`/`r_acc`/`r_cnt`, `bvalid`, `rvalid`, the
slave busy state, or any RTL next-state signal.  FP-009 compares the independent
event counters to this monitor:

```
b_acc == b_cnt + {7'b0, wr_out}
r_acc == r_cnt + {7'b0, rd_out}
```

The counters count the same public events (`wr_fire_t`, `b_hs`, `ar_hs`,
`r_hs`); the outstanding term is the monitor register, not a counter
difference.  FP-010 and FP-028 use the monitor directly
(`bvalid |-> wr_out`, `rvalid |-> rd_out`).

The auxiliary assertions in FP-009 that connect the monitor to the RTL
(`!bvalid || wr_out`, `!wr_out || wr_busy_q`, `!b_hs || wr_out`, etc.) are
assertions proved in the same induction, not assumptions.  They make the
counter relation inductive; if any were false in the RTL, the proof would fail.

## 2. Per-property history monitors

No property uses `$past`.  Previous-cycle values are explicit registers, and
every temporal comparison is guarded by `past_valid` (or by a reset-aware
guard), so the first cycle cannot compare against an uninitialized history:

| Properties | History sampled | Source |
| --- | --- | --- |
| FP-004 | `wr_fire_t`, `ar_hs` | public events |
| FP-005/006 | fire / AR handshake and response payload | public events and `wr_resp_o` |
| FP-007/008 | `bvalid`/`bresp`/`bready`, `rvalid`/`rdata`/`rresp`/`rready` | top-level outputs |
| FP-009 | fire/handshake event counters | public events |
| FP-010/028 | outstanding monitor | public events |
| FP-011/012 | `bvalid_d1_q`, `rvalid_s1_q` | plan-mandated stage-1 observation |
| FP-014 | `wr_fire_t`, `b_hs`, `r_hs` | public events |
| FP-016/017 | fire/AR events and reference expected value | public events + spec reference |
| FP-018/019 | `irq_rising`, `irq_clear`, `irq_status_q`, `wr_ok` | plan-mandated IRQ/state observations |
| FP-020/021 | `arm_count_q`, `armed_q`, `irq_ff1`, `irq_ff2`, `reg_ff2_q`, `irq_src_i` | plan-mandated IRQ chain observations |
| FP-022 | direct equation, no history | n/a |
| FP-023 | `aresetn`, `rise` | reset observation |
| FP-029 | AR/status/CTRL events and reference data | public events + spec reference |
| FP-030 | `wr_valid`, `wr_mapped`, `wr_ro`, `irq_rising`, `state` | plan-mandated state observation |

The stage-1/IRQ/state observation points are required by `formal.yaml`
(`harness_signals`); they are sampled into history registers rather than
`$past` for Yosys 0.71 compatibility.  The assertions then compare the history
against the current output, so the monitor is a delay line, not a copy of the
RTL next-state equation.

All history monitors that can hold a pre-reset value are cleared when
`rst_n_o` is low (FP-007/008/014/020/021/028 and the other reset-aware
properties).  Without this, the first post-reset cycle could compare a fresh
synchronizer output to a value captured during reset.  This was a bring-up fix;
it is not an RTL change.

## 3. Auxiliary invariants and why they are not assumptions

The one-cycle latency and outstanding properties are not inductive from the
property text alone; k-induction needs the RTL pipeline invariants.  The
following assertions are added and proved in the same run:

* FP-004/007: `bvalid_d1_q -> wr_busy_q`, `bvalid_q -> wr_busy_q`,
  `!(bvalid_d1_q && bvalid_q)` (and the read analogues in FP-004/008).
* FP-009: the monitor/RTL links listed in section 1, plus the counter relation.
* FP-010/028: the stage-1/outstanding links and the pipeline busy/mutex
  invariants.
* FP-014: the pipeline busy/mutex invariants, plus
  `b_hs -> !aw_pending_q && !w_pending_q` and the stage-1/output pending-empty
  invariants.

These are `assert` statements, so they strengthen the induction hypothesis only
after being proved; none is an `assume`.  FP-004's first version returned
`UNKNOWN` precisely because the one-cycle property was not inductive; adding
the invariants made it pass with the required `smtbmc` engine, without weakening
the property or adding an assumption of the conclusion.

## 4. Complete `assume` inventory

The only assumptions in the formal build are:

1. **Boot reset** (`formal_axi_lite_regfile_top.sv`, boot counter): `aresetn`
   is low for the first three `aclk` edges, then free.  This is the plan's
   reset story, not an assumption about the property result.  FP-023 checks the
   release itself.
2. **Reset quiescence**: while `!aresetn`, AWVALID/WVALID/ARVALID are low.
   This avoids modeling a master that starts a transaction during reset; it is
   not an AW/W or B/R order assumption.
3. **AXI VALID/payload stability**: while a VALID is high and the corresponding
   READY is low, VALID and the payload remain stable.  This is the AXI protocol
   rule used by the plan's global master-compliance assumption.  It says nothing
   about whether AW or W arrives first, or whether B or R returns first.
4. **FP-003 cutpoint**: free state variables are assumed equal to the DUT state
   at the same cycle (`rst_n_o`, `aw_pending_q_o`, `w_pending_q_o`,
   `wr_busy_q_o`, `rd_busy_q_o`).  The READY reference functions take no VALID
   argument; the proof is a state cutpoint for the combinational READY
   equations.  This is documented in `README.md` and is not an assumption of
   the READY conclusion.

There is no assumption of `bvalid`/`rvalid` timing, B/R payload, READY values,
AW/W order, B/R order, or any property conclusion.  `bready`/`rready` remain
free.

## 5. Review result

- [x] FP-009 uses an independent fire-to-handshake monitor, not a counter
  difference or RTL state.
- [x] FP-010/028 use the same monitor; no conclusion is assumed.
- [x] No `$past` in the emitted properties; history is guarded.
- [x] All monitor/reset history is cleared when reset is asserted.
- [x] Auxiliary invariants are assertions proved in the same induction.
- [x] No AW/W or B/R order assumption; no response-timing assumption.
- [x] FP-003 cutpoint is explicit and documented.
- [x] All 30 proofs pass with `smtbmc`; see `formal_summary.log`.
