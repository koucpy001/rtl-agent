// FP-010: reset abort.  PRESETn and the APB inputs are free, so reset can
// assert in IDLE, ACTIVE, or CS_HOLD.  The second assertion is triggered by the
// reset-assertion event (the first low cycle), which is the event the plan
// describes; it does not use disable iff.
module fp_010 (
  input logic        PCLK,
  input logic        PRESETn,
  input logic [11:0] PADDR,
  input logic        PSEL,
  input logic        PENABLE,
  input logic        PWRITE,
  input logic [31:0] PWDATA,
  input logic        spi_miso
);
  logic [31:0] PRDATA;
  logic        PREADY;
  logic        PSLVERR;
  logic        spi_sclk;
  logic        spi_cs_n;
  logic        spi_mosi;
  logic        spi_irq;
  logic        rst_sync_n;
  logic        frame_complete;
  logic        rx_push_ok;
  logic [1:0]  engine_state;
  logic [4:0]  int_en_q;
  logic [4:0]  int_status_q;
  logic [4:0]  tx_thresh_q;
  logic [4:0]  rx_thresh_q;
  logic        tx_done_set;
  logic        rx_ovf_set;
  logic        tx_ovf_set;
  logic        tx_push;
  logic [4:0]  tx_level_q;
  logic [4:0]  rx_level_q;

  formal_top_env u_env (
    .PCLK(PCLK), .PRESETn(PRESETn),
    .PADDR(PADDR), .PSEL(PSEL), .PENABLE(PENABLE), .PWRITE(PWRITE),
    .PWDATA(PWDATA), .spi_miso(spi_miso),
    .PRDATA(PRDATA), .PREADY(PREADY), .PSLVERR(PSLVERR),
    .spi_sclk(spi_sclk), .spi_cs_n(spi_cs_n), .spi_mosi(spi_mosi),
    .spi_irq(spi_irq),
    .rst_sync_n(rst_sync_n), .frame_complete(frame_complete),
    .rx_push_ok(rx_push_ok), .engine_state(engine_state),
    .int_en_q(int_en_q), .int_status_q(int_status_q),
    .tx_thresh_q(tx_thresh_q), .rx_thresh_q(rx_thresh_q),
    .tx_done_set(tx_done_set), .rx_ovf_set(rx_ovf_set),
    .tx_ovf_set(tx_ovf_set), .tx_push(tx_push),
    .tx_level_q(tx_level_q), .rx_level_q(rx_level_q)
  );

  logic prev_rst_n;
  logic p_reset_assert;
  assign p_reset_assert = prev_rst_n && !rst_sync_n;

  always_ff @(posedge PCLK) begin
    // While the internal reset is active no completion, push, or TX_DONE is
    // allowed, and CS is high.
    if (!rst_sync_n) begin
      assert (!frame_complete);
      assert (!rx_push_ok);
      assert (!tx_done_set);
      assert (spi_cs_n);
    end
    // The cycle after the reset assertion event must be an idle, CS-high,
    // IRQ-low state.
    if (p_reset_assert) begin
      assert (engine_state == 2'b00);
      assert (spi_cs_n);
      assert (!spi_irq);
    end
    cover (p_reset_assert);
    cover (p_reset_assert && engine_state == 2'b01);
    cover (p_reset_assert && engine_state == 2'b10);
    cover (!rst_sync_n && engine_state == 2'b01);
    cover (!rst_sync_n && engine_state == 2'b10);
    prev_rst_n <= rst_sync_n;
  end
endmodule
