// SVA checker for AXI_LITE_REGFILE.
//
// Bound to the frozen top level (axi_lite_regfile) so the RTL stays untouched.
// Every property maps to a spec requirement / S3 assertion hook:
//   A-AXI-*  : AXI4-Lite channel protocol and the fixed two-cycle pipeline
//   A-RST-*  : reset window, reset clear, and 2FF reset release
//   A-REG-*  : W1C set-wins, W1C cannot set, IRQ status stability, irq_o
//   A-IRQ-*  : irq_src_i 2FF synchronizer and per-bit reset arming
//
// Reset policy:
//   * protocol properties use `disable iff (!rst_n)`;
//   * reset properties deliberately keep the reset cycle enabled and put
//     `!rst_n` / `$rose(aresetn)` in the antecedent, so they cannot pass
//     silently while reset is active.
//
// The simulator must elaborate this file with --assert to execute the properties.
module axi_lite_regfile_checker (
  input logic        aclk,
  input logic        aresetn,
  input logic [11:0] awaddr,
  input logic [2:0]  awprot,
  input logic        awvalid,
  input logic        awready,
  input logic [31:0] wdata,
  input logic [3:0]  wstrb,
  input logic        wvalid,
  input logic        wready,
  input logic [1:0]  bresp,
  input logic        bvalid,
  input logic        bready,
  input logic [11:0] araddr,
  input logic [2:0]  arprot,
  input logic        arvalid,
  input logic        arready,
  input logic [31:0] rdata,
  input logic [1:0]  rresp,
  input logic        rvalid,
  input logic        rready,
  input logic [3:0]  irq_src_i,
  input logic        irq_o
);

  // ------------------------------------------------------------------
  // Hierarchical observations (documented VH hooks; no RTL edits)
  // ------------------------------------------------------------------
  wire        rst_n       = axi_lite_regfile.rst_n;
  wire [3:0]  irq_sync    = axi_lite_regfile.irq_sync;

  wire        aw_pending_q = axi_lite_regfile.u_axi_slave.aw_pending_q;
  wire        w_pending_q  = axi_lite_regfile.u_axi_slave.w_pending_q;
  wire        wr_busy_q    = axi_lite_regfile.u_axi_slave.wr_busy_q;
  wire        bvalid_d1_q  = axi_lite_regfile.u_axi_slave.bvalid_d1_q;
  wire        bvalid_q     = axi_lite_regfile.u_axi_slave.bvalid_q;
  wire [1:0]  bresp_d1_q   = axi_lite_regfile.u_axi_slave.bresp_d1_q;
  wire [1:0]  bresp_q      = axi_lite_regfile.u_axi_slave.bresp_q;
  wire [11:0] awaddr_q     = axi_lite_regfile.u_axi_slave.awaddr_q;
  wire [31:0] wdata_q      = axi_lite_regfile.u_axi_slave.wdata_q;
  wire [3:0]  wstrb_q      = axi_lite_regfile.u_axi_slave.wstrb_q;

  wire        rd_busy_q    = axi_lite_regfile.u_axi_slave.rd_busy_q;
  wire [11:0] araddr_q     = axi_lite_regfile.u_axi_slave.araddr_q;
  wire        rvalid_s1_q  = axi_lite_regfile.u_axi_slave.rvalid_s1_q;
  wire        rvalid_q     = axi_lite_regfile.u_axi_slave.rvalid_q;
  wire [31:0] rdata_q      = axi_lite_regfile.u_axi_slave.rdata_q;
  wire [1:0]  rresp_q      = axi_lite_regfile.u_axi_slave.rresp_q;

  wire        wr_valid     = axi_lite_regfile.wr_valid;
  wire [1:0]  wr_resp      = axi_lite_regfile.wr_resp;
  wire        rd_valid     = axi_lite_regfile.rd_valid;
  wire [11:0] rd_addr      = axi_lite_regfile.rd_addr;
  wire [31:0] rd_data      = axi_lite_regfile.rd_data;
  wire [1:0]  rd_resp      = axi_lite_regfile.rd_resp;

  wire [3:0]  irq_sync_ff1 = axi_lite_regfile.u_irq_sync.ff1_q;
  wire [3:0]  irq_sync_ff2 = axi_lite_regfile.u_irq_sync.ff2_q;

  wire [3:0]  ff2_q        = axi_lite_regfile.u_reg_block.ff2_q;
  wire [3:0]  armed_q      = axi_lite_regfile.u_reg_block.armed_q;
  wire [1:0]  arm_count_q  = axi_lite_regfile.u_reg_block.arm_count_q;
  wire [3:0]  irq_status_q = axi_lite_regfile.u_reg_block.irq_status_q;
  wire [3:0]  irq_enable_q = axi_lite_regfile.u_reg_block.irq_enable_q;
  wire        ctrl_enable_q = axi_lite_regfile.u_reg_block.ctrl_enable_q;
  wire [3:0]  irq_rising   = axi_lite_regfile.u_reg_block.irq_rising;
  wire [3:0]  irq_clear    = axi_lite_regfile.u_reg_block.irq_clear;
  wire        wr_ok        = axi_lite_regfile.u_reg_block.wr_ok;
  wire [2:0]  wr_word      = axi_lite_regfile.u_reg_block.wr_word;

  wire        rst_q1       = axi_lite_regfile.u_reset_sync.q1_q;
  wire        rst_q2       = axi_lite_regfile.u_reset_sync.q2_q;

  wire aw_present = axi_lite_regfile.u_axi_slave.aw_present;
  wire w_present  = axi_lite_regfile.u_axi_slave.w_present;

  wire aw_hs = awvalid & awready;
  wire w_hs  = wvalid  & wready;
  wire ar_hs = arvalid & arready;
  wire b_hs  = bvalid  & bready;
  wire r_hs  = rvalid  & rready;

  // awprot/arprot are ignored by contract (F-008).  This documented sink is
  // the checker-side equivalent of the RTL unused_prot sink; the behavioural
  // PROT sweep is test VS-008.
  /* verilator lint_off UNUSEDSIGNAL */
  wire unused_prot = ^{awprot, arprot};
  /* verilator lint_on UNUSEDSIGNAL */

  // ------------------------------------------------------------------
  // A-AXI: channel protocol and the fixed two-cycle response pipeline
  // ------------------------------------------------------------------

  // A-AXI-01: internal reset forces every AXI output to its reset value.
  A_AXI_01_reset_outputs: assert property (
    @(posedge aclk) (!rst_n) |->
      (awready == 1'b0 && wready == 1'b0 && arready == 1'b0 &&
       bvalid == 1'b0 && rvalid == 1'b0 &&
       bresp == 2'b00 && rresp == 2'b00 && rdata == 32'h0 && irq_o == 1'b0)
  );

  // A-AXI-02: per-channel READY equations.  READY depends on reset and
  // channel state only, never on the corresponding VALID.
  A_AXI_02a_awready_eq: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (awready == (~aw_pending_q && ~wr_busy_q))
  );
  A_AXI_02b_wready_eq: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (wready == (~w_pending_q && ~wr_busy_q))
  );
  A_AXI_02c_arready_eq: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (arready == (~rd_busy_q))
  );

  // A-AXI-03: no B/R may appear before the request handshake and only while
  // the channel is busy with that request.
  A_AXI_03a_bvalid_needs_busy: assert property (
    @(posedge aclk) disable iff (!rst_n) (bvalid |-> wr_busy_q)
  );
  A_AXI_03b_rvalid_needs_busy: assert property (
    @(posedge aclk) disable iff (!rst_n) (rvalid |-> rd_busy_q)
  );

  // A-AXI-04: BVALID/BRESP stable while BREADY is low; BVALID is a register.
  A_AXI_04a_b_stability: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((bvalid && !bready) |=> (bvalid && $stable(bresp)))
  );
  // A-AXI-05: RVALID/RDATA/RRESP stable while RREADY is low.
  A_AXI_05a_r_stability: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((rvalid && !rready) |=> (rvalid && $stable(rdata) && $stable(rresp)))
  );

  // A-AXI-06: a write fires with the same-cycle request and the busy flag is
  // set immediately; one outstanding per channel.
  A_AXI_06a_fire_enters_busy: assert property (
    @(posedge aclk) disable iff (!rst_n) (wr_valid |=> wr_busy_q)
  );
  A_AXI_06b_ar_enters_busy: assert property (
    @(posedge aclk) disable iff (!rst_n) (ar_hs |=> rd_busy_q)
  );

  // A-AXI-07: T+1 has no BVALID; T+2 has BVALID with the response captured
  // at the fire edge T.
  A_AXI_07a_no_b_at_t1: assert property (
    @(posedge aclk) disable iff (!rst_n) (wr_valid |-> ##1 !bvalid)
  );
  A_AXI_07b_b_at_t2: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (wr_valid |-> ##2 (bvalid && bresp == $past(wr_resp, 2)))
  );
  A_AXI_07c_no_b_at_t3: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((bvalid && bready) |=> !bvalid)
  );

  // A-AXI-08: read pipeline: T+1 has rd_valid and no RVALID; T+2 has RVALID
  // with the data sampled from rd_data at T+1; T+3 has no re-assertion.
  A_AXI_08a_no_r_at_t1: assert property (
    @(posedge aclk) disable iff (!rst_n) (ar_hs |-> ##1 !rvalid)
  );
  A_AXI_08b_r_at_t2: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (ar_hs |-> ##2 (rvalid && rdata == $past(rd_data, 1) && rresp == $past(rd_resp, 1)))
  );
  A_AXI_08c_no_r_at_t3: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((rvalid && rready) |=> !rvalid)
  );

  // A-AXI-09: stage-1 pulses are exactly one cycle wide and never coexist
  // with the output-stage flop.
  A_AXI_09a_b_d1_pulse: assert property (
    @(posedge aclk) disable iff (!rst_n) (bvalid_d1_q |=> !bvalid_d1_q)
  );
  A_AXI_09b_r_s1_pulse: assert property (
    @(posedge aclk) disable iff (!rst_n) (rvalid_s1_q |=> !rvalid_s1_q)
  );
  A_AXI_09c_b_stage_exclusive: assert property (
    @(posedge aclk) disable iff (!rst_n) (!(bvalid_d1_q && bvalid))
  );
  A_AXI_09d_r_stage_exclusive: assert property (
    @(posedge aclk) disable iff (!rst_n) (!(rvalid_s1_q && rvalid))
  );

  // A-AXI-10: top-level payloads come only from the output flops; the stage-1
  // pulses are never aliased to an AXI output.
  A_AXI_10a_no_alias: assert property (
    @(posedge aclk)
    ((bvalid == bvalid_q) && (bresp == bresp_q) && (rvalid == rvalid_q) &&
     (rdata == rdata_q) && (rresp == rresp_q) && (rd_valid == rvalid_s1_q))
  );

  // A-AXI-11: busy covers T through the response handshake; T+1/T+2 have
  // READY=0 and the cycle after the handshake (T+3) has READY=1 again.
  A_AXI_11a_wr_busy_t1: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (wr_valid |-> ##1 (wr_busy_q && !awready && !wready))
  );
  A_AXI_11b_wr_busy_t2: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (wr_valid |-> ##2 (wr_busy_q && !awready && !wready))
  );
  A_AXI_11c_wr_ready_t3: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (b_hs |=> (!wr_busy_q && awready && wready))
  );
  A_AXI_11d_rd_ready_t3: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (r_hs |=> (!rd_busy_q && arready))
  );

  // A-AXI-12: internal channel flag legality (S3 fsm.md section 7.1).
  A_AXI_12a_pending_exclusive: assert property (
    @(posedge aclk) disable iff (!rst_n) (!(aw_pending_q && w_pending_q))
  );
  A_AXI_12b_busy_excludes_pending: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (wr_busy_q |-> (!aw_pending_q && !w_pending_q))
  );

  // A-AXI-13: response encodings.  2'b01 is never driven; a read response is
  // only OKAY or DECERR (never SLVERR).
  A_AXI_13a_resp_encoding: assert property (
    @(posedge aclk) (bresp != 2'b01 && (rresp == 2'b00 || rresp == 2'b11))
  );

  // A-AXI-14: when a half of the write transaction must wait, the captured
  // address/data/strb are exactly the handshake-cycle values.
  A_AXI_14_aw_capture: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((aw_hs && !w_present) |=> (awaddr_q == $past(awaddr)))
  );
  A_AXI_15_w_capture: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((w_hs && !aw_present) |=> (wdata_q == $past(wdata) && wstrb_q == $past(wstrb)))
  );

  // A-AXI-16: the T+1 read address is the AR handshake-cycle address.
  A_AXI_16_rd_addr_capture: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (ar_hs |-> ##1 (rd_addr == $past(araddr)))
  );

  // A-RST-05: rst_n is the second reset-synchronizer stage, nothing else.
  A_RST_05_rst_n_eq_q2: assert property (
    @(posedge aclk) (rst_n == rst_q2)
  );

  // ------------------------------------------------------------------
  // A-RST: reset window, pipeline clear, 2FF reset release
  // ------------------------------------------------------------------

  // A-RST-01: internal reset clears every write/read pipeline register.
  A_RST_01_pipeline_clear: assert property (
    @(posedge aclk) (!rst_n) |->
      (!aw_pending_q && !w_pending_q && !wr_busy_q && !bvalid_d1_q &&
       !bvalid_q && !rd_busy_q && !rvalid_s1_q && !rvalid_q &&
       awaddr_q == 12'h0 && wdata_q == 32'h0 && wstrb_q == 4'h0 &&
       bresp_d1_q == 2'b00 && bresp_q == 2'b00 &&
       araddr_q == 12'h0 && rdata_q == 32'h0 && rresp_q == 2'b00)
  );

  // A-RST-02: internal reset clears the IRQ synchronizer and arming state.
  A_RST_02_irq_clear: assert property (
    @(posedge aclk) (!rst_n) |->
      (irq_sync == 4'h0 && irq_sync_ff1 == 4'h0 && irq_sync_ff2 == 4'h0 &&
       ff2_q == 4'h0 && armed_q == 4'h0 && arm_count_q == 2'd0 &&
       irq_status_q == 4'h0 && irq_enable_q == 4'h0 && ctrl_enable_q == 1'b0)
  );

  // A-RST-03/04: aresetn deasserts asynchronously and the internal reset is
  // released on exactly the second aclk edge.  rst_q1/q2 are the 2FF stages.
  A_RST_03_release_edge1: assert property (
    @(posedge aclk) ($rose(aresetn)) |-> ##1 (!rst_n && rst_q1)
  );
  A_RST_04_release_edge2: assert property (
    @(posedge aclk) ($rose(aresetn)) |-> ##2 rst_n
  );

  // ------------------------------------------------------------------
  // A-REG: register/IRQ data-path invariants
  // ------------------------------------------------------------------

  // A-REG-01: irq_o is the pure combinational AND-OR of status and enable.
  A_REG_01_irq_o_eq: assert property (
    @(posedge aclk) (irq_o == (rst_n && ((irq_status_q & irq_enable_q) != 4'h0)))
  );

  // A-REG-02: IRQ_STATUS only changes on a W1C write or a synchronized set.
  A_REG_02_status_stable: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((!wr_ok || wr_word != 3'd4) && irq_rising == 4'h0)
      |=> $stable(irq_status_q)
  );

  // A-REG-03/04: W1C can only clear; a synchronized set wins on the same bit.
  generate
    for (genvar i = 0; i < 4; i++) begin : g_irq_bits
      A_REG_03_w1c_no_set: assert property (
        @(posedge aclk) disable iff (!rst_n)
        ((!irq_rising[i] && !irq_status_q[i]) |=> !irq_status_q[i])
      );
      A_REG_04_set_wins: assert property (
        @(posedge aclk) disable iff (!rst_n)
        ((irq_rising[i] && irq_clear[i]) |=> irq_status_q[i])
      );
      A_REG_05_set_always: assert property (
        @(posedge aclk) disable iff (!rst_n)
        (irq_rising[i] |=> irq_status_q[i])
      );
    end
  endgenerate

  // ------------------------------------------------------------------
  // A-IRQ: irq_src_i 2FF synchronizer, edge detect, per-bit arming
  // ------------------------------------------------------------------

  A_IRQ_01_ff1_samples_raw: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((rst_n && $past(rst_n)) |-> (irq_sync_ff1 == $past(irq_src_i)))
  );
  A_IRQ_02_ff2_samples_ff1: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((rst_n && $past(rst_n)) |-> (irq_sync_ff2 == $past(irq_sync_ff1)))
  );
  A_IRQ_03_ff2_q_delayed: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((rst_n && $past(rst_n)) |-> (ff2_q == $past(irq_sync)))
  );
  A_IRQ_04_rising_eq: assert property (
    @(posedge aclk) disable iff (!rst_n)
    (irq_rising == (irq_sync & ~ff2_q & armed_q))
  );

  // A-IRQ-05: the first two edges after reset only advance arm_count.
  A_IRQ_05_no_arm_before_edge3: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((arm_count_q < 2'd2) |=> $stable(armed_q))
  );
  // A-IRQ-06: from the third edge, a bit whose current ff2 is low is armed.
  generate
    for (genvar i = 0; i < 4; i++) begin : g_arm_bits
      A_IRQ_06_arm_when_low: assert property (
        @(posedge aclk) disable iff (!rst_n)
        ((arm_count_q == 2'd2 && !irq_sync[i]) |=> armed_q[i])
      );
      // A-IRQ-07: a bit held high stays unarmed (high-through-reset rule).
      A_IRQ_07_high_stays_unarmed: assert property (
        @(posedge aclk) disable iff (!rst_n)
        ((!armed_q[i] && irq_sync[i]) |=> !armed_q[i])
      );
      // A-IRQ-08: arming is sticky until reset.
      A_IRQ_08_armed_sticky: assert property (
        @(posedge aclk) disable iff (!rst_n) (armed_q[i] |=> armed_q[i])
      );
      // A-IRQ-09: an unarmed bit can never set IRQ_STATUS.
      A_IRQ_09_unarmed_no_set: assert property (
        @(posedge aclk) disable iff (!rst_n) (!armed_q[i] |-> !irq_rising[i])
      );
    end
  endgenerate
  A_IRQ_10_arm_count_saturates: assert property (
    @(posedge aclk) disable iff (!rst_n)
    ((arm_count_q == 2'd2) |=> (arm_count_q == 2'd2))
  );

endmodule

bind axi_lite_regfile axi_lite_regfile_checker u_axi_lite_regfile_checker (.*);
