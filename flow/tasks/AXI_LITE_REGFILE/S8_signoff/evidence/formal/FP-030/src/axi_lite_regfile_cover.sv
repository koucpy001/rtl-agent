// Consolidated cover traces from formal.yaml cover_traces.
//
// The per-property cover statements live next to their assertions in
// axi_lite_regfile_props.sv.  This module collects the plan-level cover
// traces in one place for a cover-only run and as a readable checklist.
module axi_lite_regfile_cover (
  input logic        aclk,
  input logic        aresetn,
  input logic [11:0] awaddr,
  input logic [2:0]  awprot,
  input logic        awvalid,
  input logic [31:0] wdata,
  input logic [3:0]  wstrb,
  input logic        wvalid,
  input logic        bready,
  input logic [11:0] araddr,
  input logic [2:0]  arprot,
  input logic        arvalid,
  input logic        rready,
  input logic [3:0]  irq_src_i
);
  logic        awready, wready, bvalid, arready, rvalid, irq_o;
  logic [1:0]  bresp, rresp;
  logic [31:0] rdata;
  logic        rst_n_o;
  logic        aw_pending_q_o, w_pending_q_o, bvalid_d1_q_o, rvalid_s1_q_o;
  logic        aw_hs_o, w_hs_o, ar_hs_o, b_hs_o, r_hs_o, wr_fire_t;
  logic [11:0] wr_addr_o, rd_addr_o;
  logic [3:0]  irq_rising_o, irq_clear_o, irq_status_q_o, irq_enable_q_o;
  logic [3:0]  arm_count_q_o;
  logic [1:0]  wr_resp_o;

  formal_axi_lite_regfile_top u_env (.*);

  always_ff @(posedge aclk) begin
    if (rst_n_o) begin
      cover (aw_hs_o && w_hs_o);
      cover (aw_pending_q_o && !w_pending_q_o);
      cover (w_pending_q_o && !aw_pending_q_o);
      cover (bvalid && !bready);
      cover (rvalid && !rready);
      cover (bvalid && bready);
      cover (rvalid && rready);
      cover (bvalid_d1_q_o);
      cover (rvalid_s1_q_o);
      cover (wr_fire_t && ar_hs_o && (wr_addr_o == rd_addr_o));
      cover (irq_rising_o[0] && irq_clear_o[0]);
      cover (arm_count_q_o == 2'd2);
      cover (irq_status_q_o != 4'h0 && irq_enable_q_o == 4'h0);
      cover (wr_resp_o == 2'b11);
      cover (irq_o);
    end
  end
endmodule
