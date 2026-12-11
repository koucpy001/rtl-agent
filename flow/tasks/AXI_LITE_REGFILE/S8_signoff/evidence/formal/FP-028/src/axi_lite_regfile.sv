// AXI4-Lite register file top level.
//
// The port list is frozen by G1 (spec.md section 2.1).  This level contains only
// the reset synchronizer, the IRQ 2FF synchronizer, the AXI slave pipeline, the
// register block, and the wires between them.  There is no functional
// always_ff/always_comb here.
module axi_lite_regfile #(
  parameter int ADDR_W = 12,
  parameter int DATA_W = 32,
  parameter int STRB_W = 4
) (
  input  logic                 aclk,
  input  logic                 aresetn,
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
  input  logic [3:0]           irq_src_i,
  output logic                 irq_o
);

  logic               rst_n;
  logic [3:0]         irq_sync;

  logic               wr_valid;
  logic [ADDR_W-1:0]  wr_addr;
  logic [DATA_W-1:0]  wr_data;
  logic [STRB_W-1:0]  wr_strb;
  logic               wr_ready;
  logic [1:0]         wr_resp;

  logic               rd_valid;
  logic [ADDR_W-1:0]  rd_addr;
  logic               rd_ready;
  logic [DATA_W-1:0]  rd_data;
  logic [1:0]         rd_resp;

  // The one and only reset source: asynchronous assert, synchronous release.
  reset_sync u_reset_sync (
    .clk_i  (aclk),
    .arst_ni(aresetn),
    .rst_ni (rst_n)
  );

  // The one and only asynchronous data synchronizer: irq_src_i only enters
  // this instance; no functional block sees the raw asynchronous input.
  sync2_ff #(
    .WIDTH(4)
  ) u_irq_sync (
    .clk_i (aclk),
    .rst_ni(rst_n),
    .d_i   (irq_src_i),
    .q_o   (irq_sync)
  );

  axi_lite_slave #(
    .ADDR_W(ADDR_W),
    .DATA_W(DATA_W),
    .STRB_W(STRB_W)
  ) u_axi_slave (
    .aclk    (aclk),
    .rst_ni  (rst_n),
    .awaddr  (awaddr),
    .awprot  (awprot),
    .awvalid (awvalid),
    .awready (awready),
    .wdata   (wdata),
    .wstrb   (wstrb),
    .wvalid  (wvalid),
    .wready  (wready),
    .bresp   (bresp),
    .bvalid  (bvalid),
    .bready  (bready),
    .araddr  (araddr),
    .arprot  (arprot),
    .arvalid (arvalid),
    .arready (arready),
    .rdata   (rdata),
    .rresp   (rresp),
    .rvalid  (rvalid),
    .rready  (rready),
    .wr_valid(wr_valid),
    .wr_addr (wr_addr),
    .wr_data (wr_data),
    .wr_strb (wr_strb),
    .wr_ready(wr_ready),
    .wr_resp (wr_resp),
    .rd_valid(rd_valid),
    .rd_addr (rd_addr),
    .rd_ready(rd_ready),
    .rd_data (rd_data),
    .rd_resp (rd_resp)
  );

  reg_block #(
    .ADDR_W(ADDR_W),
    .DATA_W(DATA_W),
    .STRB_W(STRB_W)
  ) u_reg_block (
    .aclk      (aclk),
    .rst_ni    (rst_n),
    .wr_valid  (wr_valid),
    .wr_addr   (wr_addr),
    .wr_data   (wr_data),
    .wr_strb   (wr_strb),
    .wr_ready  (wr_ready),
    .wr_resp   (wr_resp),
    .rd_valid  (rd_valid),
    .rd_addr   (rd_addr),
    .rd_ready  (rd_ready),
    .rd_data   (rd_data),
    .rd_resp   (rd_resp),
    .irq_sync_i(irq_sync),
    .irq_o     (irq_o)
  );

endmodule
