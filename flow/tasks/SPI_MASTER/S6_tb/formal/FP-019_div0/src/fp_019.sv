// FP-019: MOSI is stable on sample edges and takes the correct shift-register
// bit on shift/drive edges (DIV fixed by parameter).
module fp_019 #(
  parameter int DIV = 0
) (
  input logic       PCLK,
  input logic [1:0] cfg_mode,
  input logic       cfg_loopback,
  input logic [7:0] tx_rdata,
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
    .cfg_enable(1'b1), .cfg_mode(cfg_mode), .cfg_loopback(cfg_loopback),
    .cfg_div(DIV[15:0]),
    .apb_ctrl_wr(1'b0), .apb_ctrl_wdata(4'd0),
    .apb_div_wr(1'b0), .apb_div_wdata(16'd0),
    .tx_rdata(tx_rdata), .tx_empty(1'b0), .spi_miso(spi_miso),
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

  logic       p_sample = 1'b0;
  logic       p_shift = 1'b0;
  logic       p_cpha1_edge0 = 1'b0;
  logic       p_mosi = 1'b0;
  logic [7:0] p_tx_shift = 8'h00;

  always_ff @(posedge PCLK) begin
    if (rst_n) begin
      if (p_sample) assert (mosi_q == p_mosi);
      if (p_shift) assert (mosi_q == p_tx_shift[6]);
      if (p_cpha1_edge0) assert (mosi_q == p_tx_shift[7]);
      cover (state == 2'b01 && half_tick && is_sample);
      cover (state == 2'b01 && half_tick && is_shift && tx_shift_en);
      cover (state == 2'b01 && half_tick && mode_q[0] && half_edge == 4'h0);
    end

    // At a continuing boundary the RTL may drive the next frame's first bit
    // when the newly latched CPHA is 0; that boundary coincides with the old
    // frame's last CPHA=1 sample edge.  Exclude that drive cycle from the
    // sample-stability check (the sampled value is still the old mosi_q).
    p_sample       <= rst_n && (state == 2'b01) && half_tick && is_sample
                      && !(last_edge && continue_run && !cpha_eff);
    p_shift        <= rst_n && (state == 2'b01) && half_tick && is_shift && tx_shift_en;
    p_cpha1_edge0  <= rst_n && (state == 2'b01) && half_tick
                      && mode_q[0] && (half_edge == 4'h0);
    p_mosi         <= mosi_q;
    p_tx_shift     <= tx_shift;
  end
endmodule
