// FP-003: CS setup/hold and divider load/tick relations (DIV fixed by
// parameter).  Counters are sampled on PCLK; the pin-level counters use the
// registered outputs and therefore include the one-cycle output latency.
module fp_003 #(
  parameter int DIV = 0
) (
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
    .cfg_div(DIV[15:0]),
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

  logic        prev_sclk;
  logic        prev_cs_n;
  logic        edge_seen;
  logic [15:0] cs_low_cycles;
  logic [15:0] hold_cycles;
  logic        hold_started;

  logic        first_edge;
  logic        cs_deassert;
  assign first_edge = rst_n && !spi_cs_n && (spi_sclk != prev_sclk) && !edge_seen;
  assign cs_deassert = rst_n && !prev_cs_n && spi_cs_n;

  // Previous-cycle capture for the counter load/tick properties.
  logic        p_start;
  logic [15:0] p_div_eff;
  logic        p_active_non_tick;
  logic        p_active_tick_nonlast;
  logic        p_active_tick_last_stop;
  logic        p_hold_non_tick;
  logic        p_hold_tick;
  logic [15:0] p_div_cnt;

  always_ff @(posedge PCLK) begin
    // Pin-level setup counter: number of prior PCLK cycles with CS low.
    if (spi_cs_n) cs_low_cycles <= 16'd0;
    else cs_low_cycles <= cs_low_cycles + 16'd1;

    // First-edge flag and edge history.
    if (spi_cs_n) edge_seen <= 1'b0;
    else if (first_edge) edge_seen <= 1'b1;

    // CS hold counter: starts at the frame-complete edge that enters CS_HOLD.
    if (spi_cs_n || !rst_n) hold_started <= 1'b0;
    else if (frame_complete && !continue_run) hold_started <= 1'b1;

    if (!rst_n || spi_cs_n) hold_cycles <= 16'd0;
    else if (frame_complete && !continue_run) hold_cycles <= 16'd0;
    else if (hold_started) hold_cycles <= hold_cycles + 16'd1;

    if (rst_n) begin
      // Setup: first edge must arrive after div_q+1 low cycles (the SCLK pin
      // is registered, so the pin edge is one cycle after the internal tick).
      if (first_edge) assert (cs_low_cycles == div_q + 16'd1);

      // Hold: CS deasserts div_q+1 sampled cycles after the last edge.
      if (cs_deassert) assert (hold_cycles == div_q + 16'd1);

      // Divider load at frame start.
      if (p_start) assert (div_cnt == p_div_eff);

      // Active non-tick cycle decrements.
      if (p_active_non_tick) assert (div_cnt == p_div_cnt - 16'd1);

      // Active tick reloads div_q except at a continuing boundary.
      if (p_active_tick_nonlast) assert (div_cnt == div_q);
      if (p_active_tick_last_stop) assert (div_cnt == div_q);

      // CS_HOLD counter decrements and terminates at zero.
      if (p_hold_non_tick) assert (div_cnt == p_div_cnt - 16'd1);
      if (p_hold_tick) assert (state == 2'b00);

      cover (frame_complete);
      cover (first_edge);
      cover (cs_deassert);
      cover (cs_low_cycles >= 16'd1);
      cover (hold_cycles >= 16'd1);
    end

    prev_sclk <= spi_sclk;
    prev_cs_n  <= spi_cs_n;

    p_start                 <= rst_n && start;
    p_div_eff               <= div_eff;
    p_active_non_tick       <= rst_n && (state == 2'b01) && !half_tick;
    p_active_tick_nonlast   <= rst_n && (state == 2'b01) && half_tick && !last_edge;
    p_active_tick_last_stop <= rst_n && (state == 2'b01) && half_tick && last_edge && !continue_run;
    p_hold_non_tick         <= rst_n && (state == 2'b10) && !half_tick_h;
    p_hold_tick             <= rst_n && (state == 2'b10) && half_tick_h;
    p_div_cnt               <= div_cnt;
  end
endmodule
