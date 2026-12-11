#!/usr/bin/env python3
"""Generate axi_lite_regfile_props.sv from the elaborated env port list.

Yosys's `.*` implicit connection requires a matching wire for every port, which
is impractical across 30 property modules.  This generator reads the JSON port
list produced by gen_top.ys and emits explicit input/output connections, then
inserts the hand-written property code for each FP.  It keeps the wrapper and
the property modules in sync with the real RTL probe list.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

HELPERS = {
    "wr_fire_t": 1,
    "aw_pending_next": 1,
    "w_pending_next": 1,
    "irq_status_next": 4,
    "wr_decode_onehot": 8,
    "state": 74,
    "ref_wr_resp": 2,
    "ref_rd_data": 32,
    "ref_rd_resp": 2,
    "wr_effect_data": 32,
}

# Each entry: id, observation outputs used by the property code, and the
# module-level code after the env instance.  The code uses the declared
# observation names and the free input names.
PROPS: list[dict] = []

COMMON = r"""
// Independent fire-to-handshake outstanding monitors.  These are used by FP-009
// and FP-010/FP-028 and are deliberately not derived from the accepted/response
// counters (see monitor_independence_review.md).
module formal_outstanding_monitor (
  input  logic aclk,
  input  logic rst_n,
  input  logic wr_fire,
  input  logic b_hs,
  input  logic ar_hs,
  input  logic r_hs,
  output logic wr_out,
  output logic rd_out
);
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
endmodule
"""


def add(pid: str, used: list[str], code: str) -> None:
    PROPS.append({"id": pid, "used": used, "code": code})


# ----------------------------------------------------------------------
# FP-001: reset outputs
# ----------------------------------------------------------------------
add(
    "FP-001",
    ["awready", "wready", "arready", "bvalid", "rvalid", "bresp", "rresp", "rdata", "irq_o", "rst_n_o"],
    r"""
  always_ff @(posedge aclk) begin
    if (!rst_n_o) begin
      assert (awready == 1'b0 && wready == 1'b0 && arready == 1'b0);
      assert (bvalid == 1'b0 && rvalid == 1'b0);
      assert (bresp == 2'b00 && rresp == 2'b00 && rdata == 32'h0);
      assert (irq_o == 1'b0);
    end
    cover (!rst_n_o && awready == 1'b0);
  end
""",
)

# ----------------------------------------------------------------------
# FP-002: READY equations
# ----------------------------------------------------------------------
add(
    "FP-002",
    ["awready", "wready", "arready", "aw_pending_q_o", "w_pending_q_o",
     "wr_busy_q_o", "rd_busy_q_o", "rst_n_o"],
    r"""
  always_ff @(posedge aclk) begin
    if (rst_n_o) begin
      assert (awready == (~aw_pending_q_o && ~wr_busy_q_o));
      assert (wready  == (~w_pending_q_o  && ~wr_busy_q_o));
      assert (arready == (~rd_busy_q_o));
    end
    cover (awready && wready && arready);
  end
""",
)

# ----------------------------------------------------------------------
# FP-003: READY cutpoint, state-only reference functions
# ----------------------------------------------------------------------
add(
    "FP-003",
    ["awready", "wready", "arready", "aw_pending_q_o", "w_pending_q_o",
     "wr_busy_q_o", "rd_busy_q_o", "rst_n_o"],
    r"""
  // Cutpoint state: free values, assumed equal to the RTL state at the same
  // cycle.  The reference READY functions take no VALID parameter, so a
  // VALID-dependent READY implementation is falsifiable here.
  logic        rst_f = 1'b0;
  logic        aw_pending_f = 1'b0;
  logic        w_pending_f = 1'b0;
  logic        wr_busy_f = 1'b0;
  logic        rd_busy_f = 1'b0;
  logic        past_valid = 1'b0;

  function automatic logic f_awready(
    input logic rst, input logic aw_pending, input logic wr_busy
  );
    f_awready = rst & ~aw_pending & ~wr_busy;
  endfunction

  function automatic logic f_wready(
    input logic rst, input logic w_pending, input logic wr_busy
  );
    f_wready = rst & ~w_pending & ~wr_busy;
  endfunction

  function automatic logic f_arready(
    input logic rst, input logic rd_busy
  );
    f_arready = rst & ~rd_busy;
  endfunction

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    assume (rst_n_o == rst_f);
    assume (aw_pending_q_o == aw_pending_f);
    assume (w_pending_q_o == w_pending_f);
    assume (wr_busy_q_o == wr_busy_f);
    assume (rd_busy_q_o == rd_busy_f);
    assert (awready == f_awready(rst_f, aw_pending_f, wr_busy_f));
    assert (wready  == f_wready (rst_f, w_pending_f,  wr_busy_f));
    assert (arready == f_arready(rst_f, rd_busy_f));
    cover (awvalid && !awready);
  end
""",
)

# ----------------------------------------------------------------------
# FP-004: no B/R at T+1
# ----------------------------------------------------------------------
add(
    "FP-004",
    ["bvalid", "rvalid", "wr_fire_t", "ar_hs_o",
     "bvalid_q_o", "bvalid_d1_q_o", "wr_busy_q_o",
     "rvalid_q_o", "rvalid_s1_q_o", "rd_busy_q_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic wr_fire_d1 = 1'b0;
  logic ar_hs_d1 = 1'b0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (rst_n_o) begin
      if (past_valid) begin
        if (wr_fire_d1) assert (!bvalid);
        if (ar_hs_d1)   assert (!rvalid);
      end
      // Auxiliary one-cycle invariants used to strengthen the induction for
      // the 1-cycle latency properties.  They are implied by the RTL: the
      // stage-1 pulse and the output response are asserted only while the
      // channel is busy, so READY (and therefore a new handshake) is low.
      assert (!bvalid_d1_q_o || wr_busy_q_o);
      assert (!bvalid_q_o || wr_busy_q_o);
      assert (!(bvalid_d1_q_o && bvalid_q_o));
      assert (!rvalid_s1_q_o || rd_busy_q_o);
      assert (!rvalid_q_o || rd_busy_q_o);
      assert (!(rvalid_s1_q_o && rvalid_q_o));
    end
    wr_fire_d1 <= wr_fire_t;
    ar_hs_d1   <= ar_hs_o;
    cover (wr_fire_t);
    cover (ar_hs_o);
  end
""",
)

# ----------------------------------------------------------------------
# FP-005: BVALID exactly at T+2 with the T response
# ----------------------------------------------------------------------
add(
    "FP-005",
    ["bvalid", "bresp", "wr_fire_t", "wr_resp_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic wr_fire_d1 = 1'b0, wr_fire_d2 = 1'b0;
  logic [1:0] wr_resp_d1 = 2'b00, wr_resp_d2 = 2'b00;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (past_valid && rst_n_o && wr_fire_d2)
      assert (bvalid && bresp == wr_resp_d2);
    if (wr_fire_t) wr_resp_d1 <= wr_resp_o;
    wr_fire_d1 <= wr_fire_t;
    wr_fire_d2 <= wr_fire_d1;
    wr_resp_d2 <= wr_resp_d1;
    cover (bvalid && bready);
  end
""",
)

# ----------------------------------------------------------------------
# FP-006: RVALID exactly at T+2
# ----------------------------------------------------------------------
add(
    "FP-006",
    ["rvalid", "ar_hs_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic ar_hs_d1 = 1'b0, ar_hs_d2 = 1'b0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (past_valid && rst_n_o && ar_hs_d2) assert (rvalid);
    ar_hs_d1 <= ar_hs_o;
    ar_hs_d2 <= ar_hs_d1;
    cover (rvalid && rready);
  end
""",
)

# ----------------------------------------------------------------------
# FP-007: B stability
# ----------------------------------------------------------------------
add(
    "FP-007",
    ["bvalid", "bresp", "bvalid_q_o", "bresp_q_o",
     "bvalid_d1_q_o", "wr_busy_q_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic bvalid_d1 = 1'b0, bready_d1 = 1'b0;
  logic [1:0] bresp_d1 = 2'b00;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (!rst_n_o) begin
      bvalid_d1 <= 1'b0;
      bready_d1 <= 1'b0;
      bresp_d1  <= 2'b00;
    end else begin
      bvalid_d1 <= bvalid;
      bready_d1 <= bready;
      bresp_d1  <= bresp;
    end
    if (rst_n_o) begin
      if (past_valid && bvalid_d1 && !bready_d1)
        assert (bvalid && bresp == bresp_d1);
      assert (bvalid == bvalid_q_o && bresp == bresp_q_o);
      // Pipeline-stage invariants: the B output and stage-1 pulse keep the
      // write channel busy, so a held B cannot be overwritten or cleared.
      assert (!bvalid_d1_q_o || wr_busy_q_o);
      assert (!bvalid_q_o || wr_busy_q_o);
      assert (!(bvalid_d1_q_o && bvalid_q_o));
    end
    cover (bvalid && !bready);
  end
""",
)

# ----------------------------------------------------------------------
# FP-008: R stability
# ----------------------------------------------------------------------
add(
    "FP-008",
    ["rvalid", "rdata", "rresp", "rvalid_q_o", "rdata_q_o", "rresp_q_o",
     "rvalid_s1_q_o", "rd_busy_q_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic rvalid_d1 = 1'b0, rready_d1 = 1'b0;
  logic [31:0] rdata_d1 = 32'h0;
  logic [1:0] rresp_d1 = 2'b00;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (!rst_n_o) begin
      rvalid_d1 <= 1'b0;
      rready_d1 <= 1'b0;
      rdata_d1  <= 32'h0;
      rresp_d1  <= 2'b00;
    end else begin
      rvalid_d1 <= rvalid;
      rready_d1 <= rready;
      rdata_d1  <= rdata;
      rresp_d1  <= rresp;
    end
    if (rst_n_o) begin
      if (past_valid && rvalid_d1 && !rready_d1)
        assert (rvalid && rdata == rdata_d1 && rresp == rresp_d1);
      assert (rvalid == rvalid_q_o && rdata == rdata_q_o && rresp == rresp_q_o);
      // Pipeline-stage invariants: the R output and stage-1 pulse keep the
      // read channel busy, so a held R cannot be overwritten or cleared.
      assert (!rvalid_s1_q_o || rd_busy_q_o);
      assert (!rvalid_q_o || rd_busy_q_o);
      assert (!(rvalid_s1_q_o && rvalid_q_o));
    end
    cover (rvalid && !rready);
  end
""",
)


# ----------------------------------------------------------------------
# FP-009: exactly one response per accepted transaction (independent monitor)
# ----------------------------------------------------------------------
add(
    "FP-009",
    ["wr_fire_t", "b_hs_o", "ar_hs_o", "r_hs_o",
     "bvalid", "rvalid", "bvalid_d1_q_o", "rvalid_s1_q_o",
     "wr_busy_q_o", "rd_busy_q_o", "rst_n_o"],
    r"""
  logic wr_out, rd_out;
  logic [7:0] b_acc = 8'd0, b_cnt = 8'd0, r_acc = 8'd0, r_cnt = 8'd0;

  formal_outstanding_monitor u_mon (
    .aclk(aclk), .rst_n(rst_n_o), .wr_fire(wr_fire_t),
    .b_hs(b_hs_o), .ar_hs(ar_hs_o), .r_hs(r_hs_o),
    .wr_out(wr_out), .rd_out(rd_out)
  );

  always_ff @(posedge aclk) begin
    if (!rst_n_o) begin
      b_acc <= 8'd0;
      b_cnt <= 8'd0;
      r_acc <= 8'd0;
      r_cnt <= 8'd0;
    end else begin
      if (wr_fire_t) b_acc <= b_acc + 8'd1;
      if (b_hs_o)    b_cnt <= b_cnt + 8'd1;
      if (ar_hs_o)   r_acc <= r_acc + 8'd1;
      if (r_hs_o)    r_cnt <= r_cnt + 8'd1;
    end
    if (rst_n_o) begin
      // Auxiliary invariants make the outstanding-count relation inductive:
      // a channel cannot fire while its outstanding flag is set, a handshake
      // only happens for an outstanding response, and the monitor flag is
      // linked to the RTL busy state.
      assert (!bvalid || wr_out);
      assert (!rvalid || rd_out);
      assert (!bvalid_d1_q_o || wr_out);
      assert (!rvalid_s1_q_o || rd_out);
      assert (!wr_out || wr_busy_q_o);
      assert (!rd_out || rd_busy_q_o);
      assert (!wr_out || !wr_fire_t);
      assert (!rd_out || !ar_hs_o);
      assert (!b_hs_o || wr_out);
      assert (!r_hs_o || rd_out);
      assert (b_acc == b_cnt + {7'b0, wr_out});
      assert (r_acc == r_cnt + {7'b0, rd_out});
    end
    cover (b_cnt == 8'd1);
    cover (r_cnt == 8'd1);
  end
""",
)

# ----------------------------------------------------------------------
# FP-010: no B/R without an outstanding request
# ----------------------------------------------------------------------
add(
    "FP-010",
    ["bvalid", "rvalid", "wr_fire_t", "b_hs_o", "ar_hs_o", "r_hs_o",
     "bvalid_d1_q_o", "rvalid_s1_q_o", "rst_n_o"],
    r"""
  logic wr_out, rd_out;

  formal_outstanding_monitor u_mon (
    .aclk(aclk), .rst_n(rst_n_o), .wr_fire(wr_fire_t),
    .b_hs(b_hs_o), .ar_hs(ar_hs_o), .r_hs(r_hs_o),
    .wr_out(wr_out), .rd_out(rd_out)
  );

  always_ff @(posedge aclk) begin
    if (rst_n_o) begin
      assert (!bvalid || wr_out);
      assert (!rvalid || rd_out);
      assert (!bvalid_d1_q_o || wr_out);
      assert (!rvalid_s1_q_o || rd_out);
      // Pipeline-stage invariants keep the outstanding monitor inductive: the
      // response and stage-1 pulse cannot overlap, and both hold the channel
      // busy so a new fire cannot start a second outstanding transaction.
      assert (!bvalid_d1_q_o || wr_busy_q_o);
      assert (!bvalid_q_o || wr_busy_q_o);
      assert (!(bvalid_d1_q_o && bvalid_q_o));
      assert (!rvalid_s1_q_o || rd_busy_q_o);
      assert (!rvalid_q_o || rd_busy_q_o);
      assert (!(rvalid_s1_q_o && rvalid_q_o));
    end
    cover (!bvalid && !rvalid);
  end
""",
)

# ----------------------------------------------------------------------
# FP-011/012: stage-1 one-cycle pulses
# ----------------------------------------------------------------------
add(
    "FP-011",
    ["bvalid_d1_q_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic pulse_d1 = 1'b0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (past_valid && rst_n_o && pulse_d1) assert (!bvalid_d1_q_o);
    pulse_d1 <= bvalid_d1_q_o;
    cover (bvalid_d1_q_o);
  end
""",
)

add(
    "FP-012",
    ["rvalid_s1_q_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic pulse_d1 = 1'b0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (past_valid && rst_n_o && pulse_d1) assert (!rvalid_s1_q_o);
    pulse_d1 <= rvalid_s1_q_o;
    cover (rvalid_s1_q_o);
  end
""",
)

# ----------------------------------------------------------------------
# FP-013: top outputs only from the output flops, no stage-1 alias
# ----------------------------------------------------------------------
add(
    "FP-013",
    ["bvalid", "bresp", "bvalid_q_o", "bresp_q_o",
     "rvalid", "rdata", "rresp", "rvalid_q_o", "rdata_q_o", "rresp_q_o",
     "rd_valid_o", "rvalid_s1_q_o", "bvalid_d1_q_o"],
    r"""
  always_ff @(posedge aclk) begin
    assert (bvalid == bvalid_q_o && bresp == bresp_q_o);
    assert (rvalid == rvalid_q_o && rdata == rdata_q_o && rresp == rresp_q_o);
    assert (rd_valid_o == rvalid_s1_q_o);
    cover (bvalid_d1_q_o && !bvalid);
  end
""",
)

# ----------------------------------------------------------------------
# FP-014: busy window and T+3 READY
# ----------------------------------------------------------------------
add(
    "FP-014",
    ["wr_fire_t", "wr_busy_q_o", "awready", "wready",
     "b_hs_o", "r_hs_o", "rd_busy_q_o", "arready",
     "bvalid_q_o", "bvalid_d1_q_o", "rvalid_q_o", "rvalid_s1_q_o",
     "aw_pending_q_o", "w_pending_q_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic fire_d1 = 1'b0, fire_d2 = 1'b0;
  logic b_hs_d1 = 1'b0, r_hs_d1 = 1'b0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (!rst_n_o) begin
      fire_d1   <= 1'b0;
      fire_d2   <= 1'b0;
      b_hs_d1   <= 1'b0;
      r_hs_d1   <= 1'b0;
    end else begin
      fire_d1   <= wr_fire_t;
      fire_d2   <= fire_d1;
      b_hs_d1   <= b_hs_o;
      r_hs_d1   <= r_hs_o;
    end
    if (rst_n_o) begin
      if (past_valid && fire_d1) assert (wr_busy_q_o && !awready && !wready);
      if (past_valid && fire_d2) assert (wr_busy_q_o && !awready && !wready);
      if (past_valid && b_hs_d1) assert (!wr_busy_q_o && awready && wready);
      if (past_valid && r_hs_d1) assert (!rd_busy_q_o && arready);
      // Pipeline-stage invariants keep the READY equations meaningful in the
      // induction: the B/R windows keep the channel busy and consume both AW/W
      // halves before the response handshake releases READY again.
      assert (!bvalid_d1_q_o || wr_busy_q_o);
      assert (!bvalid_q_o || wr_busy_q_o);
      assert (!(bvalid_d1_q_o && bvalid_q_o));
      assert (!rvalid_s1_q_o || rd_busy_q_o);
      assert (!rvalid_q_o || rd_busy_q_o);
      assert (!(rvalid_s1_q_o && rvalid_q_o));
      assert (!b_hs_o || (!aw_pending_q_o && !w_pending_q_o));
      // The write halves are consumed by the fire and no new half can be
      // accepted while the B pipeline is busy, so both stage-1 and output B
      // cycles guarantee empty pending flags.
      assert (!bvalid_d1_q_o || (!aw_pending_q_o && !w_pending_q_o));
      assert (!bvalid_q_o || (!aw_pending_q_o && !w_pending_q_o));
    end
    cover (wr_busy_q_o && !awready && !wready);
    cover (rd_busy_q_o && !arready);
  end
""",
)

# ----------------------------------------------------------------------
# FP-015: AW/W pairing and one fire per write
# ----------------------------------------------------------------------
add(
    "FP-015",
    ["wr_valid_o", "aw_present_o", "w_present_o", "wr_busy_q_o", "wr_ready_o",
     "aw_hs_o", "w_hs_o", "aw_pending_q_o", "w_pending_q_o",
     "aw_pending_next", "w_pending_next", "rst_n_o"],
    r"""
  always_ff @(posedge aclk) begin
    if (rst_n_o) begin
      assert (wr_valid_o ==
              (rst_n_o && aw_present_o && w_present_o &&
               !wr_busy_q_o && wr_ready_o));
      if (aw_hs_o && w_hs_o && !wr_busy_q_o)
        assert (wr_valid_o && !aw_pending_next && !w_pending_next);
    end
    cover (aw_pending_q_o && !w_pending_q_o);
    cover (w_pending_q_o && !aw_pending_q_o);
  end
""",
)

# ----------------------------------------------------------------------
# FP-016: T write visible to a T read (bmc)
# ----------------------------------------------------------------------
add(
    "FP-016",
    ["wr_fire_t", "ar_hs_o", "wr_addr_o", "wr_ok_o", "rdata",
     "wr_effect_data", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic fire_d1 = 1'b0, fire_d2 = 1'b0;
  logic [31:0] expected_d1 = 32'h0, expected_d2 = 32'h0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (past_valid && rst_n_o && fire_d2) assert (rdata == expected_d2);
    if (wr_fire_t && ar_hs_o && (wr_addr_o == araddr) && wr_ok_o)
      expected_d1 <= wr_effect_data;
    fire_d1 <= (wr_fire_t && ar_hs_o && (wr_addr_o == araddr) && wr_ok_o);
    fire_d2 <= fire_d1;
    expected_d2 <= expected_d1;
    cover (wr_fire_t && ar_hs_o && wr_addr_o == araddr);
  end
""",
)

# ----------------------------------------------------------------------
# FP-017: T+1 write is pre-edge for the T read (bmc)
# ----------------------------------------------------------------------
add(
    "FP-017",
    ["ar_hs_o", "araddr_q_o", "wr_fire_t", "wr_addr_o", "wr_ok_o",
     "ref_rd_data", "rdata", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic ar_d1 = 1'b0, wr_d1 = 1'b0, wr_d2 = 1'b0;
  logic [31:0] old_d1 = 32'h0, old_d2 = 32'h0;
  logic t1_hit;

  assign t1_hit = ar_d1 && wr_fire_t && (araddr_q_o == wr_addr_o) && wr_ok_o;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (past_valid && rst_n_o && wr_d2) assert (rdata == old_d2);
    if (t1_hit) old_d1 <= ref_rd_data;
    wr_d1 <= t1_hit;
    wr_d2 <= wr_d1;
    old_d2 <= old_d1;
    ar_d1 <= ar_hs_o;
    cover (ar_d1 && wr_fire_t);
  end
""",
)

# ----------------------------------------------------------------------
# FP-018: same-edge IRQ set wins over W1C clear
# ----------------------------------------------------------------------
add(
    "FP-018",
    ["irq_rising_o", "irq_clear_o", "irq_status_q_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic [3:0] rising_d1 = 4'h0, clear_d1 = 4'h0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    rising_d1 <= irq_rising_o;
    clear_d1 <= irq_clear_o;
    cover (irq_rising_o[0] && irq_clear_o[0]);
  end

  generate
    for (genvar i = 0; i < 4; i++) begin : g_set_wins
      always_ff @(posedge aclk) begin
        if (past_valid && rst_n_o && rising_d1[i] && clear_d1[i])
          assert (irq_status_q_o[i]);
      end
    end
  endgenerate
""",
)

# ----------------------------------------------------------------------
# FP-019: W1C only clears, reads do not change status, sticky holds
# ----------------------------------------------------------------------
add(
    "FP-019",
    ["irq_rising_o", "irq_clear_o", "irq_status_q_o", "irq_status_next",
     "wr_ok_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic wr_ok_d1 = 1'b0;
  logic [3:0] rising_d1 = 4'h0, status_d1 = 4'h0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    wr_ok_d1 <= wr_ok_o;
    rising_d1 <= irq_rising_o;
    status_d1 <= irq_status_q_o;
    cover (irq_clear_o != 4'h0);
  end

  generate
    for (genvar i = 0; i < 4; i++) begin : g_no_set
      always_ff @(posedge aclk) begin
        if (rst_n_o && !irq_rising_o[i] &&
            !(irq_status_q_o[i] && !irq_clear_o[i]))
          assert (!irq_status_next[i]);
      end
    end
  endgenerate

  always_ff @(posedge aclk) begin
    if (past_valid && rst_n_o && !wr_ok_d1 && rising_d1 == 4'h0)
      assert (irq_status_q_o == status_d1);
  end
""",
)

# ----------------------------------------------------------------------
# FP-020: per-bit arming rules
# ----------------------------------------------------------------------
add(
    "FP-020",
    ["arm_count_q_o", "armed_q_o", "irq_ff2_o", "irq_rising_o", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic [1:0] arm_d1 = 2'd0;
  logic [3:0] armed_d1 = 4'h0, ff2_d1 = 4'h0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (!rst_n_o) begin
      arm_d1   <= 2'd0;
      armed_d1 <= 4'h0;
      ff2_d1   <= 4'h0;
    end else begin
      arm_d1   <= arm_count_q_o;
      armed_d1 <= armed_q_o;
      ff2_d1   <= irq_ff2_o;
    end
    cover (arm_count_q_o == 2'd2);
    cover (!armed_q_o[3] && irq_ff2_o[3]);
  end

  generate
    for (genvar i = 0; i < 4; i++) begin : g_arm_rules
      always_ff @(posedge aclk) begin
        if (past_valid && rst_n_o && arm_d1 < 2'd2)
          assert (armed_q_o[i] == armed_d1[i]);
        if (past_valid && rst_n_o && arm_d1 == 2'd2 && !ff2_d1[i])
          assert (armed_q_o[i]);
        if (past_valid && rst_n_o && !armed_d1[i] && ff2_d1[i])
          assert (!armed_q_o[i]);
        if (past_valid && rst_n_o && armed_d1[i])
          assert (armed_q_o[i]);
        if (rst_n_o && !armed_q_o[i])
          assert (!irq_rising_o[i]);
      end
    end
  endgenerate
""",
)

# ----------------------------------------------------------------------
# FP-021: IRQ 2FF synchronizer and second-stage edge detect
# ----------------------------------------------------------------------
add(
    "FP-021",
    ["irq_ff1_o", "irq_ff2_o", "reg_ff2_q_o", "irq_rising_o", "armed_q_o",
     "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic [3:0] src_d1 = 4'h0, ff1_d1 = 4'h0, ff2_d1 = 4'h0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (!rst_n_o) begin
      src_d1 <= 4'h0;
      ff1_d1 <= 4'h0;
      ff2_d1 <= 4'h0;
    end else begin
      src_d1 <= irq_src_i;
      ff1_d1 <= irq_ff1_o;
      ff2_d1 <= irq_ff2_o;
    end
    if (past_valid && rst_n_o) begin
      assert (irq_ff1_o == src_d1);
      assert (irq_ff2_o == ff1_d1);
      assert (reg_ff2_q_o == ff2_d1);
    end
    if (rst_n_o)
      assert (irq_rising_o == (irq_ff2_o & ~reg_ff2_q_o & armed_q_o));
    cover (irq_ff2_o && !reg_ff2_q_o);
  end
""",
)

# ----------------------------------------------------------------------
# FP-022: irq_o equation and masked-status behavior
# ----------------------------------------------------------------------
add(
    "FP-022",
    ["irq_o", "irq_status_q_o", "irq_enable_q_o", "irq_rising_o",
     "irq_ff2_o", "reg_ff2_q_o", "armed_q_o", "rst_n_o"],
    r"""
  always_ff @(posedge aclk) begin
    assert (irq_o == (rst_n_o && ((irq_status_q_o & irq_enable_q_o) != 4'h0)));
    if (rst_n_o && irq_enable_q_o == 4'h0)
      assert (irq_rising_o == (irq_ff2_o & ~reg_ff2_q_o & armed_q_o));
    cover (irq_o);
    cover (!irq_o && irq_status_q_o != 4'h0);
  end
""",
)

# ----------------------------------------------------------------------
# FP-023: reset_sync asynchronous assert and exact two-edge release
# ----------------------------------------------------------------------
add(
    "FP-023",
    ["rst_n_o", "rst_q1_o"],
    r"""
  logic past_valid = 1'b0;
  logic past_valid2 = 1'b0;
  logic aresetn_d1 = 1'b0, aresetn_d2 = 1'b0;
  logic rise_d1 = 1'b0, rise_d2 = 1'b0;

  always_ff @(posedge aclk) begin
    past_valid  <= 1'b1;
    past_valid2 <= past_valid;
    if (!aresetn) begin
      assert (!rst_n_o);
      assert (!rst_q1_o);
    end
    if (past_valid && !aresetn_d1) assert (!rst_n_o);

    rise_d1 <= (!aresetn_d1 && aresetn);
    rise_d2 <= rise_d1;

    // $rose(arst_ni) |-> ##1 (!rst_n && q1_q).  The SVA disable iff
    // (!arst_ni) abort is emulated by requiring aresetn high on every cycle
    // since the rise; a mid-window async assertion must not leave a stale
    // rise pulse that incorrectly demands release.
    if (past_valid && rise_d1 && aresetn && aresetn_d1)
      assert (!rst_n_o && rst_q1_o);

    // $rose(arst_ni) |-> ##2 rst_n, with the same continuous-high guard.
    if (past_valid2 && rise_d2 && aresetn && aresetn_d1 && aresetn_d2)
      assert (rst_n_o);

    aresetn_d1 <= aresetn;
    aresetn_d2 <= aresetn_d1;
    cover (!aresetn);
    cover (rst_n_o);
  end
""",
)

# ----------------------------------------------------------------------
# FP-024: address-error priority over RO SLVERR
# ----------------------------------------------------------------------
add(
    "FP-024",
    ["wr_resp_o", "wr_mapped_o", "wr_ro_o", "rst_n_o"],
    r"""
  always_ff @(posedge aclk) begin
    if (rst_n_o) begin
      if (!wr_mapped_o) assert (wr_resp_o == 2'b11);
      if (wr_mapped_o && wr_ro_o) assert (wr_resp_o == 2'b10);
      if (wr_mapped_o && !wr_ro_o) assert (wr_resp_o == 2'b00);
    end
    cover (!wr_mapped_o && wr_ro_o);
  end
""",
)

# ----------------------------------------------------------------------
# FP-025: mapped decode, high-bit/alignment non-aliasing
# ----------------------------------------------------------------------
add(
    "FP-025",
    ["wr_decode_onehot", "wr_addr_o", "wr_mapped_o", "rd_addr_o", "rd_mapped_o",
     "rst_n_o"],
    r"""
  always_ff @(posedge aclk) begin
    if (rst_n_o) begin
      assert ($onehot0(wr_decode_onehot));
      if (wr_addr_o[11:5] != 5'd0 || wr_addr_o[1:0] != 2'b00)
        assert (!wr_mapped_o);
      if (rd_addr_o[11:5] != 5'd0 || rd_addr_o[1:0] != 2'b00)
        assert (!rd_mapped_o);
    end
    cover (wr_mapped_o);
  end
""",
)

# ----------------------------------------------------------------------
# FP-026: PROT ignored (spec-derived reference functions)
# ----------------------------------------------------------------------
add(
    "FP-026",
    ["wr_resp_o", "ref_wr_resp", "rd_data_o", "ref_rd_data",
     "rd_resp_o", "ref_rd_resp", "rst_n_o"],
    r"""
  always_ff @(posedge aclk) begin
    if (rst_n_o) begin
      assert (wr_resp_o == ref_wr_resp);
      assert (rd_data_o == ref_rd_data);
      assert (rd_resp_o == ref_rd_resp);
    end
    cover (awprot != 3'b000);
    cover (arprot != 3'b000);
  end
""",
)

# ----------------------------------------------------------------------
# FP-027: response encodings
# ----------------------------------------------------------------------
add(
    "FP-027",
    ["bresp", "rresp", "rst_n_o"],
    r"""
  always_ff @(posedge aclk) begin
    if (rst_n_o) begin
      assert (bresp != 2'b01);
      assert (rresp == 2'b00 || rresp == 2'b11);
      assert (rresp != 2'b01);
    end
    cover (bresp == 2'b10);
    cover (bresp == 2'b11);
    cover (rresp == 2'b11);
  end
""",
)

# ----------------------------------------------------------------------
# FP-028: reset clears pending/busy/pipeline, no stale response
# ----------------------------------------------------------------------
add(
    "FP-028",
    ["aw_pending_q_o", "w_pending_q_o", "wr_busy_q_o", "bvalid_d1_q_o",
     "bvalid_q_o", "rd_busy_q_o", "rvalid_s1_q_o", "rvalid_q_o",
     "awaddr_q_o", "wdata_q_o", "wstrb_q_o", "bresp_d1_q_o", "bresp_q_o",
     "araddr_q_o", "rdata_q_o", "rresp_q_o", "bvalid",
     "wr_fire_t", "b_hs_o", "ar_hs_o", "r_hs_o", "rst_n_o"],
    r"""
  logic wr_out, rd_out;

  formal_outstanding_monitor u_mon (
    .aclk(aclk), .rst_n(rst_n_o), .wr_fire(wr_fire_t),
    .b_hs(b_hs_o), .ar_hs(ar_hs_o), .r_hs(r_hs_o),
    .wr_out(wr_out), .rd_out(rd_out)
  );

  always_ff @(posedge aclk) begin
    if (!rst_n_o) begin
      assert (!aw_pending_q_o && !w_pending_q_o && !wr_busy_q_o);
      assert (!bvalid_d1_q_o && !bvalid_q_o && !rd_busy_q_o);
      assert (!rvalid_s1_q_o && !rvalid_q_o);
      assert (awaddr_q_o == 12'h0 && wdata_q_o == 32'h0 && wstrb_q_o == 4'h0);
      assert (bresp_d1_q_o == 2'b00 && bresp_q_o == 2'b00);
      assert (araddr_q_o == 12'h0 && rdata_q_o == 32'h0 && rresp_q_o == 2'b00);
    end
    if (rst_n_o) begin
      assert (!bvalid || wr_out);
      assert (!rvalid || rd_out);
      assert (!bvalid_d1_q_o || wr_out);
      assert (!rvalid_s1_q_o || rd_out);
      assert (!bvalid_d1_q_o || wr_busy_q_o);
      assert (!bvalid_q_o || wr_busy_q_o);
      assert (!(bvalid_d1_q_o && bvalid_q_o));
      assert (!rvalid_s1_q_o || rd_busy_q_o);
      assert (!rvalid_q_o || rd_busy_q_o);
      assert (!(rvalid_s1_q_o && rvalid_q_o));
    end
    cover (!rst_n_o && bvalid_q_o == 1'b0);
  end
""",
)

# ----------------------------------------------------------------------
# FP-029: STATUS T+1 sample and CTRL T+1 pre-edge (bmc)
# ----------------------------------------------------------------------
add(
    "FP-029",
    ["ar_hs_o", "ref_rd_data", "rdata", "wr_fire_t", "wr_addr_o",
     "ctrl_enable_q_o", "rst_n_o"],
    r"""
  localparam logic [11:0] STATUS_ADDR = 12'h00C;
  localparam logic [11:0] CTRL_ADDR   = 12'h008;

  logic past_valid = 1'b0;
  logic ar_status_d1 = 1'b0, ar_status_d2 = 1'b0;
  logic [31:0] status_d1 = 32'h0;
  logic ar_ctrl_d1 = 1'b0, wr_ctrl_d1 = 1'b0, wr_ctrl_d2 = 1'b0;
  logic old_ctrl_d1 = 1'b0, old_ctrl_d2 = 1'b0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (past_valid && rst_n_o && ar_status_d2) assert (rdata == status_d1);
    if (past_valid && rst_n_o && wr_ctrl_d2) assert (rdata[0] == old_ctrl_d2);

    if (ar_status_d1) status_d1 <= ref_rd_data;
    ar_status_d2 <= ar_status_d1;
    ar_status_d1 <= (ar_hs_o && araddr == STATUS_ADDR);

    if (ar_ctrl_d1 && wr_fire_t && wr_addr_o == CTRL_ADDR)
      old_ctrl_d1 <= ctrl_enable_q_o;
    wr_ctrl_d1 <= (ar_ctrl_d1 && wr_fire_t && wr_addr_o == CTRL_ADDR);
    wr_ctrl_d2 <= wr_ctrl_d1;
    old_ctrl_d2 <= old_ctrl_d1;
    ar_ctrl_d1 <= (ar_hs_o && araddr == CTRL_ADDR);

    cover (ar_hs_o && araddr == STATUS_ADDR);
  end
""",
)

# ----------------------------------------------------------------------
# FP-030: reads and error accesses do not change state
# ----------------------------------------------------------------------
add(
    "FP-030",
    ["wr_valid_o", "wr_mapped_o", "wr_ro_o", "irq_rising_o", "state", "rst_n_o"],
    r"""
  logic past_valid = 1'b0;
  logic wr_valid_d1 = 1'b0, wr_mapped_d1 = 1'b0, wr_ro_d1 = 1'b0;
  logic [3:0] rising_d1 = 4'h0;
  logic [73:0] state_d1 = 74'h0;

  always_ff @(posedge aclk) begin
    past_valid <= 1'b1;
    if (past_valid && rst_n_o) begin
      if (!wr_valid_d1 && rising_d1 == 4'h0)
        assert (state == state_d1);
      if (wr_valid_d1 && (!wr_mapped_d1 || wr_ro_d1) && rising_d1 == 4'h0)
        assert (state == state_d1);
    end
    wr_valid_d1 <= wr_valid_o;
    wr_mapped_d1 <= wr_mapped_o;
    wr_ro_d1 <= wr_ro_o;
    rising_d1 <= irq_rising_o;
    state_d1 <= state;
    cover (wr_valid_o && !wr_mapped_o);
    cover (wr_valid_o && wr_ro_o);
  end
""",
)


def build(json_path: Path) -> str:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    top = data["modules"]["axi_lite_regfile"]
    ports = list(top["ports"].items())
    inputs = [(n, i) for n, i in ports if i["direction"] == "input"]
    outputs = {n: len(i["bits"]) for n, i in ports if i["direction"] == "output"}
    outputs.update(HELPERS)

    lines = [
        "// Formal properties for AXI_LITE_REGFILE (S6 Phase 3).",
        "//",
        "// GENERATED by gen_props.py.  The installed Yosys native frontend does",
        "// not accept concurrent SVA, so each property is an immediate assertion",
        "// inside always_ff @(posedge aclk), with explicit previous-cycle registers",
        "// replacing $past.  Property identity, mode, depth and reset story are in",
        "// the corresponding FP-xxx.sby and S4_vplan/formal.yaml.",
        "//",
        "// Reset policy: disable iff (!rst_n) properties are guarded by rst_n_o;",
        "// reset-window properties are checked whenever their antecedent holds;",
        "// previous-cycle assertions are guarded by past_valid.  No assertion assumes",
        "// its own conclusion.",
        "",
        COMMON,
        "",
    ]

    used_by_id = {p["id"]: p["used"] for p in PROPS}
    # Auto-add any DUT output/helper referenced by the property code but omitted
    # from the hand-written used list.  Without this, Verilog creates an
    # implicit unconnected wire, which would make the property vacuously
    # falsifiable (e.g. a missing rvalid observation).
    for prop in PROPS:
        code_ids = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", prop["code"]))
        for name in outputs:
            if name in code_ids and name not in prop["used"]:
                prop["used"].append(name)
    used_by_id = {p["id"]: p["used"] for p in PROPS}
    # Validate every used output exists.
    for pid, used in used_by_id.items():
        for name in used:
            if name not in outputs:
                raise SystemExit(f"{pid}: unknown observation output {name}")

    for prop in PROPS:
        pid = prop["id"]
        used = prop["used"]
        lines.append(f"// {pid}")
        lines.append(f"module {pid.replace('-', '_').lower()} (")
        port_decls = []
        for name, info in inputs:
            width = len(info["bits"])
            if width == 1:
                port_decls.append(f"  input logic        {name}")
            else:
                port_decls.append(f"  input logic [{width - 1}:0] {name}")
        lines.append(",\n".join(port_decls))
        lines.append(");")
        # Observation declarations.
        for name in used:
            width = outputs[name]
            if width == 1:
                lines.append(f"  logic        {name};")
            else:
                lines.append(f"  logic [{width - 1}:0] {name};")
        lines.append("")
        # Instance: all inputs, only used outputs.
        conns = [f"    .{name}({name})" for name, _ in inputs]
        conns += [f"    .{name}({name})" for name in used]
        lines.append("  formal_axi_lite_regfile_top u_env (")
        lines.append(",\n".join(conns))
        lines.append("  );")
        lines.append(prop["code"].rstrip())
        lines.append("endmodule")
        lines.append("")

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.write_text(build(args.json), encoding="utf-8")
    print(f"wrote {args.out} with {len(PROPS)} property modules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
