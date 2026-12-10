// FP-004: CS is low in ACTIVE/CS_HOLD and high in IDLE; the registered CS
// output is exactly the IDLE-state decode.
module fp_004 (
  input logic PCLK,
  input logic tx_empty,
  input logic spi_miso
);
  logic [1:0] rst_cnt = 2'b00;
  logic       rst_n;
  assign rst_n = (rst_cnt == 2'b10);
  always_ff @(posedge PCLK) begin
    if (rst_cnt != 2'b10) rst_cnt <= rst_cnt + 2'd1;
  end

  logic [1:0]  state;
  logic [1:0]  state_next;
  logic [15:0] div_cnt;
  logic [15:0] div_q;
  logic [3:0]  half_edge;
  logic [1:0]  mode_q;
  logic        loopback_q;
  logic [7:0]  tx_shift;
  logic [7:0]  rx_shift;
  logic        sclk_q;
  logic        mosi_q;
  logic        cs_n_q;
  logic        enable_eff;
  logic [1:0]  mode_eff;
  logic        cpol_eff;
  logic        cpha_eff;
  logic        loopback_eff;
  logic [15:0] div_eff;
  logic        start;
  logic        continue_run;
  logic        half_tick;
  logic        half_tick_h;
  logic        last_edge;
  logic        is_sample;
  logic        is_shift;
  logic        tx_shift_en;
  logic        spi_sclk;
  logic        spi_cs_n;
  logic        spi_mosi;
  logic        busy;
  logic        tx_pop;
  logic        frame_complete;
  logic [7:0]  rx_push_data;

  formal_engine_env u_env (
    .PCLK(PCLK), .rst_sync_n(rst_n),
    .cfg_enable(1'b1), .cfg_mode(2'b00), .cfg_loopback(1'b0),
    .cfg_div(16'd0),
    .apb_ctrl_wr(1'b0), .apb_ctrl_wdata(4'd0),
    .apb_div_wr(1'b0), .apb_div_wdata(16'd0),
    .tx_rdata(8'hA5), .tx_empty(tx_empty), .spi_miso(spi_miso),
    .spi_sclk(spi_sclk), .spi_cs_n(spi_cs_n), .spi_mosi(spi_mosi),
    .busy(busy), .tx_pop(tx_pop), .frame_complete(frame_complete),
    .rx_push_data(rx_push_data),
    .state(state), .state_next(state_next), .div_cnt(div_cnt), .div_q(div_q),
    .half_edge(half_edge), .mode_q(mode_q), .loopback_q(loopback_q),
    .tx_shift(tx_shift), .rx_shift(rx_shift), .sclk_q(sclk_q),
    .mosi_q(mosi_q), .cs_n_q(cs_n_q), .enable_eff(enable_eff),
    .mode_eff(mode_eff), .cpol_eff(cpol_eff), .cpha_eff(cpha_eff),
    .loopback_eff(loopback_eff), .div_eff(div_eff), .start(start),
    .continue_run(continue_run), .half_tick(half_tick),
    .half_tick_h(half_tick_h), .last_edge(last_edge),
    .is_sample(is_sample), .is_shift(is_shift),
    .tx_shift_en(tx_shift_en)
  );

  always_ff @(posedge PCLK) begin
    if (rst_n) begin
      if (state == 2'b01) assert (!spi_cs_n);
      if (state == 2'b10) assert (!spi_cs_n);
      assert (spi_cs_n == (state == 2'b00));
      cover (state == 2'b01 && !spi_cs_n);
      cover (state == 2'b10 && !spi_cs_n);
      cover (state == 2'b00 && spi_cs_n);
    end
  end
endmodule
