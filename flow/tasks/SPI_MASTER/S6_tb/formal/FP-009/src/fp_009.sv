// FP-009: threshold flags set only on a qualifying FIFO event and a
// false-to-true transition; a threshold write alone cannot set a flag.
module fp_009 (
  input logic        PCLK,
  input logic [11:0] PADDR,
  input logic        PSEL,
  input logic        PENABLE,
  input logic        PWRITE,
  input logic [31:0] PWDATA,
  input logic [4:0]  tx_level,
  input logic [4:0]  tx_level_next,
  input logic        tx_pop_ok,
  input logic [4:0]  rx_level,
  input logic [4:0]  rx_level_next,
  input logic        rx_push_ok
);
  logic [1:0] rst_cnt = 2'b00;
  logic       rst_n;
  assign rst_n = (rst_cnt == 2'b10);
  always_ff @(posedge PCLK) begin
    if (rst_cnt != 2'b10) rst_cnt <= rst_cnt + 2'd1;
  end

  logic [31:0] PRDATA;
  logic        PREADY;
  logic        PSLVERR;
  logic        cfg_enable;
  logic [1:0]  cfg_mode;
  logic        cfg_loopback;
  logic [15:0] cfg_div;
  logic        apb_ctrl_wr;
  logic [3:0]  apb_ctrl_wdata;
  logic        apb_div_wr;
  logic [15:0] apb_div_wdata;
  logic        tx_push;
  logic [7:0]  tx_push_data;
  logic        rx_pop;
  logic        spi_irq;
  logic [4:0]  int_en_q;
  logic [4:0]  int_status_q;
  logic [4:0]  int_status_next;
  logic [4:0]  tx_thresh_q;
  logic [4:0]  rx_thresh_q;
  logic        tx_low_prev_q;
  logic        rx_high_prev_q;
  logic [4:0]  w1c_mask;
  logic [4:0]  set_mask;
  logic        tx_thresh_set;
  logic        rx_thresh_set;
  logic        tx_cond_pre;
  logic        tx_cond_next;
  logic        rx_cond_pre;
  logic        rx_cond_next;
  logic        tx_ovf_set;
  logic        rx_ovf_set;
  logic        tx_done_set;
  logic        addr_aligned;
  logic        addr_hit;
  logic        apb_access;
  logic        apb_write;
  logic        apb_read;
  logic        wr_ctrl;
  logic        wr_clk_div;
  logic        wr_int_en;
  logic        wr_int_status;
  logic        wr_tx_data;
  logic        wr_tx_thresh;
  logic        wr_rx_thresh;
  logic        rd_rx_data;

  formal_apb_env u_env (
    .PCLK(PCLK), .rst_sync_n(rst_n),
    .PADDR(PADDR), .PSEL(PSEL), .PENABLE(PENABLE), .PWRITE(PWRITE),
    .PWDATA(PWDATA),
    .tx_level(tx_level), .tx_full(1'b0), .tx_empty(1'b0),
    .tx_push_ok(1'b0), .tx_pop_ok(tx_pop_ok),
    .tx_level_next(tx_level_next),
    .rx_level(rx_level), .rx_full(1'b0), .rx_empty(1'b0),
    .rx_push_ok(rx_push_ok), .rx_level_next(rx_level_next),
    .rx_rdata(8'h00), .frame_complete(1'b0), .busy(1'b0),
    .PRDATA(PRDATA), .PREADY(PREADY), .PSLVERR(PSLVERR),
    .cfg_enable(cfg_enable), .cfg_mode(cfg_mode),
    .cfg_loopback(cfg_loopback), .cfg_div(cfg_div),
    .apb_ctrl_wr(apb_ctrl_wr), .apb_ctrl_wdata(apb_ctrl_wdata),
    .apb_div_wr(apb_div_wr), .apb_div_wdata(apb_div_wdata),
    .tx_push(tx_push), .tx_push_data(tx_push_data), .rx_pop(rx_pop),
    .spi_irq(spi_irq),
    .int_en_q(int_en_q), .int_status_q(int_status_q),
    .int_status_next(int_status_next), .tx_thresh_q(tx_thresh_q),
    .rx_thresh_q(rx_thresh_q), .tx_low_prev_q(tx_low_prev_q),
    .rx_high_prev_q(rx_high_prev_q), .w1c_mask(w1c_mask),
    .set_mask(set_mask), .tx_thresh_set(tx_thresh_set),
    .rx_thresh_set(rx_thresh_set), .tx_cond_pre(tx_cond_pre),
    .tx_cond_next(tx_cond_next), .rx_cond_pre(rx_cond_pre),
    .rx_cond_next(rx_cond_next), .tx_ovf_set(tx_ovf_set),
    .rx_ovf_set(rx_ovf_set), .tx_done_set(tx_done_set),
    .addr_aligned(addr_aligned), .addr_hit(addr_hit),
    .apb_access(apb_access), .apb_write(apb_write), .apb_read(apb_read),
    .wr_ctrl(wr_ctrl), .wr_clk_div(wr_clk_div), .wr_int_en(wr_int_en),
    .wr_int_status(wr_int_status), .wr_tx_data(wr_tx_data),
    .wr_tx_thresh(wr_tx_thresh), .wr_rx_thresh(wr_rx_thresh),
    .rd_rx_data(rd_rx_data)
  );

  always_ff @(posedge PCLK) begin
    if (rst_n) begin
      if (tx_thresh_set) assert (tx_pop_ok && tx_cond_next && !tx_cond_pre);
      if (!tx_pop_ok) assert (!tx_thresh_set);
      if (wr_tx_thresh && !tx_pop_ok) assert (!tx_thresh_set);

      if (rx_thresh_set) assert (rx_push_ok && rx_cond_next && !rx_cond_pre);
      if (!rx_push_ok) assert (!rx_thresh_set);
      if (wr_rx_thresh && !rx_push_ok) assert (!rx_thresh_set);

      cover (tx_thresh_set);
      cover (rx_thresh_set);
      cover (wr_tx_thresh && !tx_pop_ok);
      cover (tx_cond_pre && !tx_cond_next);
    end
  end
endmodule
