// FP-017: reset values at the first cycle after rst_sync_n releases.  The
// harness drives PRESETn low for two cycles, then releases; APB is idle so no
// side effect can alter the reset values.
module fp_017 (
  input logic PCLK
);
  logic [2:0] rst_cnt = 3'd0;
  logic       preset_n;
  assign preset_n = (rst_cnt == 3'd2);

  always_ff @(posedge PCLK) begin
    if (rst_cnt != 3'd2) rst_cnt <= rst_cnt + 3'd1;
  end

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
    .PCLK(PCLK), .PRESETn(preset_n),
    .PADDR(12'h000), .PSEL(1'b0), .PENABLE(1'b0), .PWRITE(1'b0),
    .PWDATA(32'h0000_0000), .spi_miso(1'b0),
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
  always_ff @(posedge PCLK) begin
    if (prev_rst_n === 1'b0 && rst_sync_n === 1'b1) begin
      assert (int_en_q == 5'h00);
      assert (int_status_q == 5'h00);
      assert (tx_thresh_q == 5'h00);
      assert (rx_thresh_q == 5'h01);
      assert (tx_level_q == 5'h00);
      assert (rx_level_q == 5'h00);
      assert (spi_cs_n == 1'b1);
      assert (spi_sclk == 1'b0);
      assert (spi_mosi == 1'b0);
      assert (spi_irq == 1'b0);
      assert (PREADY == 1'b1);
      assert (PSLVERR == 1'b0);
      assert (PRDATA == 32'h0000_0000);
    end
    cover (prev_rst_n === 1'b0 && rst_sync_n === 1'b1);
    prev_rst_n <= rst_sync_n;
  end
endmodule
