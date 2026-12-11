// AXI4-Lite slave channel and fixed two-cycle response pipeline.
//
// The channel control uses flags rather than an encoded FSM:
//   write: aw_pending_q / w_pending_q / wr_busy_q / bvalid_d1_q / bvalid_q
//   read : rd_busy_q / rvalid_s1_q / rvalid_q
//
// Write contract:
//   later AW/W handshake at T -> register side effect at T -> bvalid_d1_q is a
//   one-cycle pulse at T+1 -> bresp_q/bvalid_q load at the T+1 edge -> BVALID is
//   high at T+2 -> B handshake at T+2 when BREADY -> next write at T+3.
//
// Read contract:
//   AR handshake at T -> araddr_q captures the address at T -> rvalid_s1_q is a
//   one-cycle pulse at T+1 -> rd_valid=1 and rd_addr=araddr_q at T+1 -> the
//   combinational rdata_s1/rresp_s1 sample is loaded into rdata_q/rresp_q/
//   rvalid_q at the T+1 edge -> RVALID is high at T+2 -> R handshake at T+2
//   when RREADY -> next read at T+3.
//
// bvalid/bresp/rvalid/rdata/rresp are driven only by the output flops.  The
// stage-1 pulse flops are never aliased to the AXI outputs.
module axi_lite_slave #(
  parameter int ADDR_W = 12,
  parameter int DATA_W = 32,
  parameter int STRB_W = 4
) (
  input  logic                 aclk,
  input  logic                 rst_ni,
  input  logic [ADDR_W-1:0]    awaddr,
  input  logic [2:0]           awprot,
  input  logic                 awvalid,
  output logic                 awready,
  input  logic [DATA_W-1:0]    wdata,
  input  logic [STRB_W-1:0]    wstrb,
  input  logic                 wvalid,
  output logic                 wready,
  output logic [1:0]           bresp,
  output logic                 bvalid,
  input  logic                 bready,
  input  logic [ADDR_W-1:0]    araddr,
  input  logic [2:0]           arprot,
  input  logic                 arvalid,
  output logic                 arready,
  output logic [DATA_W-1:0]    rdata,
  output logic [1:0]           rresp,
  output logic                 rvalid,
  input  logic                 rready,
  output logic                 wr_valid,
  output logic [ADDR_W-1:0]    wr_addr,
  output logic [DATA_W-1:0]    wr_data,
  output logic [STRB_W-1:0]    wr_strb,
  input  logic                 wr_ready,
  input  logic [1:0]           wr_resp,
  output logic                 rd_valid,
  output logic [ADDR_W-1:0]    rd_addr,
  input  logic                 rd_ready,
  input  logic [DATA_W-1:0]    rd_data,
  input  logic [1:0]           rd_resp
);

  // Write-channel capture, busy, stage-1 and output state.
  logic                 aw_pending_q;
  logic                 w_pending_q;
  logic                 wr_busy_q;
  logic [ADDR_W-1:0]    awaddr_q;
  logic [DATA_W-1:0]    wdata_q;
  logic [STRB_W-1:0]    wstrb_q;
  logic [1:0]           bresp_d1_q;
  logic                 bvalid_d1_q;
  logic [1:0]           bresp_q;
  logic                 bvalid_q;

  // Read-channel busy, address, stage-1 and output state.
  logic                 rd_busy_q;
  logic [ADDR_W-1:0]    araddr_q;
  logic                 rvalid_s1_q;
  logic [DATA_W-1:0]    rdata_q;
  logic [1:0]           rresp_q;
  logic                 rvalid_q;

  // Stage-1 combinational samples (not flops).
  logic [DATA_W-1:0]    rdata_s1;
  logic [1:0]           rresp_s1;

  logic aw_hs;
  logic w_hs;
  logic ar_hs;
  logic b_hs;
  logic r_hs;
  logic aw_present;
  logic w_present;

  /* verilator lint_off UNUSEDSIGNAL */
  // awprot/arprot are ignored by contract (F-008).  rd_ready is the constant
  // rst_ni integration contract (no wait states) and must not gate rd_valid.
  // These sinks are the documented single consumers of those inputs.
  logic unused_prot;
  logic unused_rd_ready;
  assign unused_prot = ^{awprot, arprot};
  assign unused_rd_ready = rd_ready;
  /* verilator lint_on UNUSEDSIGNAL */

  // READY is a function of reset and state only; it never depends on VALID.
  assign awready = rst_ni & ~aw_pending_q & ~wr_busy_q;
  assign wready  = rst_ni & ~w_pending_q  & ~wr_busy_q;
  assign arready = rst_ni & ~rd_busy_q;

  assign aw_hs = awvalid & awready;
  assign w_hs  = wvalid  & wready;
  assign ar_hs = arvalid & arready;
  assign b_hs  = bvalid_q & bready;
  assign r_hs  = rvalid_q & rready;

  assign aw_present = aw_pending_q | aw_hs;
  assign w_present  = w_pending_q  | w_hs;

  // Same-cycle write request at T.  wr_ready is constant rst_ni, so a
  // handshake can never be accepted without issuing the internal request.
  assign wr_valid = rst_ni & aw_present & w_present & ~wr_busy_q & wr_ready;
  assign wr_addr  = aw_pending_q ? awaddr_q : awaddr;
  assign wr_data  = w_pending_q  ? wdata_q  : wdata;
  assign wr_strb  = w_pending_q  ? wstrb_q  : wstrb;

  // AXI outputs are explicit output flops only.  Never alias stage-1 pulses.
  assign bvalid = bvalid_q;
  assign bresp  = bresp_q;
  assign rvalid = rvalid_q;
  assign rdata  = rdata_q;
  assign rresp  = rresp_q;

  // Read request and T+1 stage-1 combinational sample.
  assign rd_valid = rvalid_s1_q;
  assign rd_addr  = araddr_q;
  assign rdata_s1 = rd_data;
  assign rresp_s1 = rd_resp;

  always_ff @(posedge aclk or negedge rst_ni) begin
    if (!rst_ni) begin
      aw_pending_q <= 1'b0;
      w_pending_q  <= 1'b0;
      wr_busy_q    <= 1'b0;
      awaddr_q     <= '0;
      wdata_q      <= '0;
      wstrb_q      <= '0;
      bresp_d1_q   <= 2'b00;
      bvalid_d1_q  <= 1'b0;
      bresp_q      <= 2'b00;
      bvalid_q     <= 1'b0;
      rd_busy_q    <= 1'b0;
      araddr_q     <= '0;
      rvalid_s1_q  <= 1'b0;
      rdata_q      <= '0;
      rresp_q      <= 2'b00;
      rvalid_q     <= 1'b0;
    end else begin
      // T: capture or consume the AW and W halves of one write transaction.
      // A write fire consumes a pending half at the same edge, so capture wins
      // only when the half is not part of the current fire.
      aw_pending_q <= (aw_pending_q | aw_hs) & ~wr_valid;
      w_pending_q  <= (w_pending_q  | w_hs)  & ~wr_valid;

      if (aw_hs & ~wr_valid) begin
        awaddr_q <= awaddr;
      end

      if (w_hs & ~wr_valid) begin
        wdata_q <= wdata;
        wstrb_q <= wstrb;
      end

      // T: sample the write response and launch the two-stage B pipeline.
      if (wr_valid) begin
        bresp_d1_q <= wr_resp;
      end
      bvalid_d1_q <= wr_valid;
      wr_busy_q   <= wr_valid | (wr_busy_q & ~b_hs);

      // T: capture the read address and launch the two-stage R pipeline.
      if (ar_hs) begin
        araddr_q <= araddr;
      end
      rvalid_s1_q <= ar_hs;
      rd_busy_q   <= ar_hs | (rd_busy_q & ~r_hs);

      // T+1: load the explicit output stage from the stage-1 sample.  The
      // load branch has priority over the handshake clear so a pulse and an
      // output handshake can never lose an update.
      if (bvalid_d1_q) begin
        bresp_q  <= bresp_d1_q;
        bvalid_q <= bvalid_d1_q;
      end else if (b_hs) begin
        bvalid_q <= 1'b0;
      end

      if (rvalid_s1_q) begin
        rdata_q  <= rdata_s1;
        rresp_q  <= rresp_s1;
        rvalid_q <= rvalid_s1_q;
      end else if (r_hs) begin
        rvalid_q <= 1'b0;
      end
    end
  end

endmodule
