// FP-014: no frame start when disabled, reset, or TX-empty.  The start
// antecedent uses enable_eff (the G2-R1 APB-priority effective enable), which
// resolves the S6-Q1 formal-harness ambiguity.
module fp_014 (
  input logic       PCLK,
  input logic       cfg_enable,
  input logic       tx_empty,
  input logic       apb_ctrl_wr,
  input logic [3:0] apb_ctrl_wdata,
  input logic       spi_miso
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
    .cfg_enable(cfg_enable), .cfg_mode(2'b00), .cfg_loopback(1'b0),
    .cfg_div(16'd0),
    .apb_ctrl_wr(apb_ctrl_wr), .apb_ctrl_wdata(apb_ctrl_wdata),
    .apb_div_wr(1'b0), .apb_div_wdata(16'd0),
    .tx_rdata(8'h5A), .tx_empty(tx_empty), .spi_miso(spi_miso),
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

  logic p_idle_blocked;
  always_ff @(posedge PCLK) begin
    p_idle_blocked <= rst_n && (state == 2'b00) && (!enable_eff || tx_empty);
    if (rst_n) begin
      if (p_idle_blocked) begin
        assert (state == 2'b00);
        assert (spi_cs_n);
      end
      assert (start == ((state == 2'b00) && enable_eff && !tx_empty));
      cover (state == 2'b00 && !enable_eff && !tx_empty);
      cover (state == 2'b00 && enable_eff && tx_empty);
      cover (state == 2'b00 && enable_eff && !tx_empty);
    end
  end

  // Reset is asserted asynchronously; CS must be high while rst_sync_n is low.
  always_ff @(posedge PCLK) begin
    if (!rst_n) assert (spi_cs_n);
  end
endmodule
