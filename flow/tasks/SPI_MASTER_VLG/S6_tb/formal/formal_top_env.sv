// Thin structural environment around the probe-instrumented full top.
module formal_top_env (
  input  logic        PCLK,
  input  logic        PRESETn,

  input  logic [11:0] PADDR,
  input  logic        PSEL,
  input  logic        PENABLE,
  input  logic        PWRITE,
  input  logic [31:0] PWDATA,
  input  logic        spi_miso,

  output logic [31:0] PRDATA,
  output logic        PREADY,
  output logic        PSLVERR,
  output logic        spi_sclk,
  output logic        spi_cs_n,
  output logic        spi_mosi,
  output logic        spi_irq,

  output logic        rst_sync_n,
  output logic        frame_complete,
  output logic        rx_push_ok,
  output logic [1:0]  engine_state,
  output logic [4:0]  int_en_q,
  output logic [4:0]  int_status_q,
  output logic [4:0]  tx_thresh_q,
  output logic [4:0]  rx_thresh_q,
  output logic        tx_done_set,
  output logic        rx_ovf_set,
  output logic        tx_ovf_set,
  output logic        tx_push,
  output logic [4:0]  tx_level_q,
  output logic [4:0]  rx_level_q
);

  spi_master_top u_dut (
    .PCLK           (PCLK),
    .PRESETn        (PRESETn),
    .PADDR          (PADDR),
    .PSEL           (PSEL),
    .PENABLE        (PENABLE),
    .PWRITE         (PWRITE),
    .PWDATA         (PWDATA),
    .PRDATA         (PRDATA),
    .PREADY         (PREADY),
    .PSLVERR        (PSLVERR),
    .spi_sclk       (spi_sclk),
    .spi_cs_n       (spi_cs_n),
    .spi_mosi       (spi_mosi),
    .spi_miso       (spi_miso),
    .spi_irq        (spi_irq),
    .rst_sync_n_o   (rst_sync_n),
    .frame_complete_o(frame_complete),
    .rx_push_ok_o   (rx_push_ok),
    .engine_state_o (engine_state),
    .int_en_q_o     (int_en_q),
    .int_status_q_o (int_status_q),
    .tx_thresh_q_o  (tx_thresh_q),
    .rx_thresh_q_o  (rx_thresh_q),
    .tx_done_set_o  (tx_done_set),
    .rx_ovf_set_o   (rx_ovf_set),
    .tx_ovf_set_o   (tx_ovf_set),
    .tx_push_o      (tx_push),
    .tx_level_q_o   (tx_level_q),
    .rx_level_q_o   (rx_level_q)
  );

endmodule
