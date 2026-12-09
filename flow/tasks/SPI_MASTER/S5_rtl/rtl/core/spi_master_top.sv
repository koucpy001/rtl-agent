// SPI master top level: APB3 register interface, TX/RX FIFOs, frame engine, and
// reset synchronizer.
//
// The port list is frozen by the G1 interface (spec.md Table 2.1).  There are
// no test, debug, or scan ports.  The top level contains no sequential logic
// other than the reset synchronizer; the module outputs are direct connections
// to the top-level ports.
module spi_master_top (
  input  logic         PCLK,
  input  logic         PRESETn,

  input  logic [11:0]  PADDR,
  input  logic         PSEL,
  input  logic         PENABLE,
  input  logic         PWRITE,
  input  logic [31:0]  PWDATA,
  output logic [31:0]  PRDATA,
  output logic         PREADY,
  output logic         PSLVERR,

  output logic         spi_sclk,
  output logic         spi_cs_n,
  output logic         spi_mosi,
  input  logic         spi_miso,
  output logic         spi_irq
);

  logic rst_sync_n;

  // APB read/response nets.
  logic [31:0] prdata_int;
  logic        pready_int;
  logic        pslverr_int;

  // SPI pin nets.
  logic spi_sclk_int;
  logic spi_cs_n_int;
  logic spi_mosi_int;
  logic spi_irq_int;

  // TX FIFO interface.
  logic        tx_push;
  logic [7:0]  tx_push_data;
  logic        tx_pop;
  logic [7:0]  tx_rdata;
  logic        tx_full;
  logic        tx_empty;
  logic [4:0]  tx_level;
  logic [4:0]  tx_level_next;
  logic        tx_push_ok;
  logic        tx_pop_ok;

  // RX FIFO interface.
  logic        rx_push;
  logic [7:0]  rx_push_data;
  logic        rx_pop;
  logic [7:0]  rx_rdata;
  logic        rx_full;
  logic        rx_empty;
  logic [4:0]  rx_level;
  logic [4:0]  rx_level_next;
  logic        rx_push_ok;

  // Register/engine configuration interface.
  logic        cfg_enable;
  logic [1:0]  cfg_mode;
  logic        cfg_loopback;
  logic [15:0] cfg_div;
  logic        apb_ctrl_wr;
  logic [3:0]  apb_ctrl_wdata;
  logic        apb_div_wr;
  logic [15:0] apb_div_wdata;

  // Engine status.
  logic        busy;
  logic        frame_complete;

  assign PRDATA   = prdata_int;
  assign PREADY   = pready_int;
  assign PSLVERR  = pslverr_int;
  assign spi_sclk = spi_sclk_int;
  assign spi_cs_n = spi_cs_n_int;
  assign spi_mosi = spi_mosi_int;
  assign spi_irq  = spi_irq_int;

  spi_reset_sync #(
    .STAGES(2)
  ) u_reset_sync (
    .PCLK      (PCLK),
    .PRESETn   (PRESETn),
    .rst_sync_n(rst_sync_n)
  );

  spi_fifo #(
    .DW(8),
    .DEPTH(16),
    .PTR_W(4),
    .LEVEL_W(5)
  ) u_tx_fifo (
    .PCLK      (PCLK),
    .rst_sync_n(rst_sync_n),
    .push      (tx_push),
    .push_data (tx_push_data),
    .pop       (tx_pop),
    .rdata     (tx_rdata),
    .full      (tx_full),
    .empty     (tx_empty),
    .level     (tx_level),
    .level_next(tx_level_next),
    .push_ok   (tx_push_ok),
    .pop_ok    (tx_pop_ok)
  );

  /* verilator lint_off PINCONNECTEMPTY */
  // RX FIFO pop_ok is intentionally not used at the top: the APB read mux
  // uses rx_empty, and spi_fifo qualifies the pop internally (coding_plan
  // 5.5; the RX pop qualification is not an APB register input).
  spi_fifo #(
    .DW(8),
    .DEPTH(16),
    .PTR_W(4),
    .LEVEL_W(5)
  ) u_rx_fifo (
    .PCLK      (PCLK),
    .rst_sync_n(rst_sync_n),
    .push      (rx_push),
    .push_data (rx_push_data),
    .pop       (rx_pop),
    .rdata     (rx_rdata),
    .full      (rx_full),
    .empty     (rx_empty),
    .level     (rx_level),
    .level_next(rx_level_next),
    .push_ok   (rx_push_ok),
    .pop_ok    ()
  );
  /* verilator lint_on PINCONNECTEMPTY */

  spi_apb_regs #(
    .ADDR_W(12),
    .DATA_W(32),
    .LEVEL_W(5)
  ) u_apb_regs (
    .PCLK           (PCLK),
    .rst_sync_n     (rst_sync_n),
    .PADDR          (PADDR),
    .PSEL           (PSEL),
    .PENABLE        (PENABLE),
    .PWRITE         (PWRITE),
    .PWDATA         (PWDATA),
    .PRDATA         (prdata_int),
    .PREADY         (pready_int),
    .PSLVERR        (pslverr_int),
    .tx_level       (tx_level),
    .tx_full        (tx_full),
    .tx_empty       (tx_empty),
    .tx_push_ok     (tx_push_ok),
    .tx_pop_ok      (tx_pop_ok),
    .tx_level_next  (tx_level_next),
    .rx_level       (rx_level),
    .rx_full        (rx_full),
    .rx_empty       (rx_empty),
    .rx_push_ok     (rx_push_ok),
    .rx_level_next  (rx_level_next),
    .rx_rdata       (rx_rdata),
    .frame_complete (frame_complete),
    .busy           (busy),
    .cfg_enable     (cfg_enable),
    .cfg_mode       (cfg_mode),
    .cfg_loopback   (cfg_loopback),
    .cfg_div        (cfg_div),
    .apb_ctrl_wr    (apb_ctrl_wr),
    .apb_ctrl_wdata (apb_ctrl_wdata),
    .apb_div_wr     (apb_div_wr),
    .apb_div_wdata  (apb_div_wdata),
    .tx_push        (tx_push),
    .tx_push_data   (tx_push_data),
    .rx_pop         (rx_pop),
    .spi_irq        (spi_irq_int)
  );

  spi_engine #(
    .DIV_W(16),
    .DATA_W(8)
  ) u_engine (
    .PCLK          (PCLK),
    .rst_sync_n    (rst_sync_n),
    .cfg_enable    (cfg_enable),
    .cfg_mode      (cfg_mode),
    .cfg_loopback  (cfg_loopback),
    .cfg_div       (cfg_div),
    .apb_ctrl_wr   (apb_ctrl_wr),
    .apb_ctrl_wdata(apb_ctrl_wdata),
    .apb_div_wr    (apb_div_wr),
    .apb_div_wdata (apb_div_wdata),
    .tx_rdata      (tx_rdata),
    .tx_empty      (tx_empty),
    .spi_miso      (spi_miso),
    .spi_sclk      (spi_sclk_int),
    .spi_cs_n      (spi_cs_n_int),
    .spi_mosi      (spi_mosi_int),
    .busy          (busy),
    .tx_pop        (tx_pop),
    .frame_complete(frame_complete),
    .rx_push_data  (rx_push_data)
  );

  assign rx_push = frame_complete;

endmodule
