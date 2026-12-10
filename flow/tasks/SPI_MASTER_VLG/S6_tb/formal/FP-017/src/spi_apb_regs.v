// Verilog-2001 port of the signed-off SPI_MASTER spi_apb_regs.sv.
// Mechanical syntax translation only: module name, ports, parameters, register
// map, side effects, same-cycle arbitration, and reset values are unchanged.
//
// APB3 register file, address decode, read mux, side-effect strobes, and
// interrupt/threshold block for the SPI master.
//
// Zero wait states: PREADY is tied high and PSLVERR is tied low.  Every side
// effect is a one-cycle strobe at the rising PCLK edge that ends the APB3
// access phase (PSEL=1, PENABLE=1, PREADY=1).  Reads are combinational.
//
// The read mux is split: the 16:1 RX FIFO mux is selected directly onto
// PRDATA, in parallel with the small register-file mux (microarch.md 5.3).
module spi_apb_regs #(
  parameter ADDR_W  = 12,
  parameter DATA_W  = 32,
  parameter LEVEL_W = 5
) (
  input  wire                  PCLK,
  input  wire                  rst_sync_n,

  input  wire [ADDR_W-1:0]     PADDR,
  input  wire                  PSEL,
  input  wire                  PENABLE,
  input  wire                  PWRITE,
  /* verilator lint_off UNUSEDSIGNAL */
  // Bits [31:16] are reserved APB write-data bits and are ignored by the
  // register map (F-007); they are part of the frozen 32-bit APB interface.
  input  wire [DATA_W-1:0]     PWDATA,
  /* verilator lint_on UNUSEDSIGNAL */
  output reg  [DATA_W-1:0]     PRDATA,
  output wire                  PREADY,
  output wire                  PSLVERR,

  input  wire [LEVEL_W-1:0]    tx_level,
  input  wire                  tx_full,
  input  wire                  tx_empty,
  input  wire                  tx_push_ok,
  input  wire                  tx_pop_ok,
  input  wire [LEVEL_W-1:0]    tx_level_next,

  input  wire [LEVEL_W-1:0]    rx_level,
  input  wire                  rx_full,
  input  wire                  rx_empty,
  input  wire                  rx_push_ok,
  input  wire [LEVEL_W-1:0]    rx_level_next,
  input  wire [7:0]            rx_rdata,

  input  wire                  frame_complete,
  input  wire                  busy,

  output reg                   cfg_enable,
  output reg  [1:0]            cfg_mode,
  output reg                   cfg_loopback,
  output reg  [15:0]           cfg_div,
  output wire                  apb_ctrl_wr,
  output wire [3:0]            apb_ctrl_wdata,
  output wire                  apb_div_wr,
  output wire [15:0]           apb_div_wdata,

  output wire                  tx_push,
  output wire [7:0]            tx_push_data,
  output wire                  rx_pop,

  output wire                  spi_irq
);

  localparam [9:0] WORD_CTRL       = 10'd0;
  localparam [9:0] WORD_CLK_DIV    = 10'd1;
  localparam [9:0] WORD_STATUS     = 10'd2;
  localparam [9:0] WORD_INT_EN     = 10'd3;
  localparam [9:0] WORD_INT_STATUS = 10'd4;
  localparam [9:0] WORD_TX_DATA    = 10'd5;
  localparam [9:0] WORD_RX_DATA    = 10'd6;
  localparam [9:0] WORD_TX_THRESH  = 10'd7;
  localparam [9:0] WORD_RX_THRESH  = 10'd8;
  localparam [9:0] LAST_REG        = 10'd8;

  wire [9:0]  word_addr;
  wire        addr_aligned;
  wire        addr_hit;
  wire        apb_access;
  wire        apb_write;
  wire        apb_read;

  wire        wr_ctrl;
  wire        wr_clk_div;
  wire        wr_int_en;
  wire        wr_int_status;
  wire        wr_tx_data;
  wire        wr_tx_thresh;
  wire        wr_rx_thresh;
  wire        rd_rx_data;

  wire [4:0]  w1c_mask;
  wire [4:0]  set_mask;
  wire [4:0]  int_status_next;
  wire [4:0]  tx_thresh_eff;
  wire [4:0]  rx_thresh_eff;
  wire        tx_cond_pre;
  wire        tx_cond_next;
  wire        tx_thresh_set;
  wire        rx_cond_pre;
  wire        rx_cond_next;
  wire        rx_thresh_set;
  wire        tx_ovf_set;
  wire        rx_ovf_set;
  wire        tx_done_set;

  wire        sel_rx;
  wire        sel_reg;
  reg  [DATA_W-1:0] regfile_rdata;

  reg  [4:0]  int_en_q;
  reg  [4:0]  int_status_q;
  reg  [4:0]  tx_thresh_q;
  reg  [4:0]  rx_thresh_q;
  reg         tx_low_prev_q;
  reg         rx_high_prev_q;

  // ---------------------------------------------------------------------
  // APB3 decode
  // ---------------------------------------------------------------------
  assign PREADY      = 1'b1;
  assign PSLVERR     = 1'b0;
  assign word_addr   = PADDR[11:2];
  assign addr_aligned = (PADDR[1:0] == 2'b00);
  assign addr_hit    = addr_aligned && (word_addr <= LAST_REG);
  assign apb_access  = PSEL && PENABLE && PREADY;
  assign apb_write   = apb_access && PWRITE  && addr_hit;
  assign apb_read    = apb_access && !PWRITE && addr_hit;

  assign wr_ctrl       = apb_write && (word_addr == WORD_CTRL);
  assign wr_clk_div    = apb_write && (word_addr == WORD_CLK_DIV);
  assign wr_int_en     = apb_write && (word_addr == WORD_INT_EN);
  assign wr_int_status = apb_write && (word_addr == WORD_INT_STATUS);
  assign wr_tx_data    = apb_write && (word_addr == WORD_TX_DATA);
  assign wr_tx_thresh  = apb_write && (word_addr == WORD_TX_THRESH);
  assign wr_rx_thresh  = apb_write && (word_addr == WORD_RX_THRESH);
  assign rd_rx_data    = apb_read  && (word_addr == WORD_RX_DATA);

  // Same-cycle values for the engine's frame-boundary decision (G2-R1).
  assign apb_ctrl_wr    = wr_ctrl;
  assign apb_ctrl_wdata = PWDATA[3:0];
  assign apb_div_wr     = wr_clk_div;
  assign apb_div_wdata  = PWDATA[15:0];

  // FIFO side-effect ports.
  assign tx_push      = wr_tx_data;
  assign tx_push_data = PWDATA[7:0];
  assign rx_pop       = rd_rx_data;

  // ---------------------------------------------------------------------
  // Threshold history and event set strobes
  // ---------------------------------------------------------------------
  assign tx_thresh_eff = wr_tx_thresh ? PWDATA[4:0] : tx_thresh_q;
  assign tx_cond_pre   = wr_tx_thresh ? (tx_level <= PWDATA[4:0]) : tx_low_prev_q;
  assign tx_cond_next  = (tx_level_next <= tx_thresh_eff);
  assign tx_thresh_set = tx_pop_ok && tx_cond_next && !tx_cond_pre;

  assign rx_thresh_eff = wr_rx_thresh ? PWDATA[4:0] : rx_thresh_q;
  assign rx_cond_pre   = wr_rx_thresh ? (rx_level >= PWDATA[4:0]) : rx_high_prev_q;
  assign rx_cond_next  = (rx_level_next >= rx_thresh_eff);
  assign rx_thresh_set = rx_push_ok && rx_cond_next && !rx_cond_pre;

  assign tx_ovf_set  = rst_sync_n && tx_push && !tx_push_ok;
  assign rx_ovf_set  = frame_complete && !rx_push_ok;
  assign tx_done_set = frame_complete;

  assign w1c_mask       = wr_int_status ? PWDATA[4:0] : 5'h0;
  assign set_mask       = {rx_ovf_set, tx_ovf_set, tx_done_set,
                           rx_thresh_set, tx_thresh_set};
  assign int_status_next = (int_status_q & ~w1c_mask) | set_mask;

  assign spi_irq        = |(int_status_q & int_en_q);

  // ---------------------------------------------------------------------
  // Read data
  // ---------------------------------------------------------------------
  assign sel_rx  = rst_sync_n && apb_read && (word_addr == WORD_RX_DATA) && !rx_empty;
  assign sel_reg = rst_sync_n && apb_read &&
                   ((word_addr != WORD_RX_DATA) || rx_empty);

  always @* begin
    regfile_rdata = {DATA_W{1'b0}};
    case (word_addr)
      WORD_CTRL: begin
        regfile_rdata = {28'h0, cfg_loopback, cfg_mode, cfg_enable};
      end
      WORD_CLK_DIV: begin
        regfile_rdata = {16'h0000, cfg_div};
      end
      WORD_STATUS: begin
        regfile_rdata = {17'h0, rx_level, tx_level,
                         rx_empty, rx_full, tx_empty, tx_full, busy};
      end
      WORD_INT_EN: begin
        regfile_rdata = {27'h0, int_en_q};
      end
      WORD_INT_STATUS: begin
        regfile_rdata = {27'h0, int_status_q};
      end
      WORD_TX_DATA: begin
        regfile_rdata = {DATA_W{1'b0}};
      end
      WORD_RX_DATA: begin
        regfile_rdata = {DATA_W{1'b0}};
      end
      WORD_TX_THRESH: begin
        regfile_rdata = {27'h0, tx_thresh_q};
      end
      WORD_RX_THRESH: begin
        regfile_rdata = {27'h0, rx_thresh_q};
      end
      default: begin
        regfile_rdata = {DATA_W{1'b0}};
      end
    endcase
  end

  always @* begin
    PRDATA = {DATA_W{1'b0}};
    if (sel_rx) begin
      PRDATA = {{(DATA_W-8){1'b0}}, rx_rdata};
    end else if (sel_reg) begin
      PRDATA = regfile_rdata;
    end
  end

  // ---------------------------------------------------------------------
  // Register file, interrupt flags, and threshold history
  // ---------------------------------------------------------------------
  always @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      cfg_enable    <= 1'b0;
      cfg_mode      <= 2'b00;
      cfg_loopback  <= 1'b0;
      cfg_div       <= 16'h0000;
      int_en_q      <= 5'h00;
      int_status_q  <= 5'h00;
      tx_thresh_q   <= 5'h00;
      rx_thresh_q   <= 5'h01;
      tx_low_prev_q <= 1'b1;
      rx_high_prev_q <= 1'b0;
    end else begin
      if (wr_ctrl) begin
        cfg_enable   <= PWDATA[0];
        cfg_mode     <= PWDATA[2:1];
        cfg_loopback <= PWDATA[3];
      end
      if (wr_clk_div) begin
        cfg_div <= PWDATA[15:0];
      end
      if (wr_int_en) begin
        int_en_q <= PWDATA[4:0];
      end
      if (wr_tx_thresh) begin
        tx_thresh_q <= PWDATA[4:0];
      end
      if (wr_rx_thresh) begin
        rx_thresh_q <= PWDATA[4:0];
      end
      int_status_q   <= int_status_next;
      tx_low_prev_q  <= tx_cond_next;
      rx_high_prev_q <= rx_cond_next;
    end
  end

endmodule
