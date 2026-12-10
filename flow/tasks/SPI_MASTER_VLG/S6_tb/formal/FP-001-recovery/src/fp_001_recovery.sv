// FP-001 recovery companion.  The DUT is the real spi_engine with its state
// flip-flop D input routed through the harness for exactly one cycle.  The
// RTL next-state logic is not modified: state_next_o is the original D value,
// and the harness forces 2'b11 for one cycle before letting the RTL recover.
module fp_001_recovery (
  input logic PCLK
);
  logic [1:0]  state;
  logic [1:0]  state_next;
  logic        frame_complete;
  logic        spi_cs_n;

  logic [1:0]  state_next_in;
  logic        force_illegal;
  logic [2:0]  inject_cnt = 3'd0;

  // Drive the state D input with the illegal encoding for one cycle after
  // reset release, then hand control back to the RTL next-state logic.
  always_ff @(posedge PCLK) begin
    if (inject_cnt != 3'd3) inject_cnt <= inject_cnt + 3'd1;
  end
  assign force_illegal = (inject_cnt == 3'd1);
  assign state_next_in = force_illegal ? 2'b11 : state_next;

  spi_engine u_dut (
    .PCLK(PCLK),
    .rst_sync_n(1'b1),
    .cfg_enable(1'b1),
    .cfg_mode(2'b00),
    .cfg_loopback(1'b0),
    .cfg_div(16'd0),
    .apb_ctrl_wr(1'b0),
    .apb_ctrl_wdata(4'd0),
    .apb_div_wr(1'b0),
    .apb_div_wdata(16'd0),
    .tx_rdata(8'hA5),
    .tx_empty(1'b0),
    .spi_miso(1'b0),
    .spi_sclk(),
    .spi_cs_n(spi_cs_n),
    .spi_mosi(),
    .busy(),
    .tx_pop(),
    .frame_complete(frame_complete),
    .rx_push_data(),
    .state_o(state),
    .state_next_o(state_next),
    .div_cnt_o(),
    .div_q_o(),
    .half_edge_o(),
    .mode_q_o(),
    .loopback_q_o(),
    .tx_shift_o(),
    .rx_shift_o(),
    .sclk_q_o(),
    .mosi_q_o(),
    .cs_n_q_o(),
    .state_next_in(state_next_in)
  );

  logic prev_illegal = 1'b0;
  always_ff @(posedge PCLK) begin
    prev_illegal <= (state == 2'b11);
    if (prev_illegal) begin
      assert (state == 2'b00);
      assert (!frame_complete);
      assert (spi_cs_n);
    end
    cover (state == 2'b11);
    cover (prev_illegal);
  end
endmodule
