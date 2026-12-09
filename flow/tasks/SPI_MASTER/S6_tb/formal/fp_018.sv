// FP-018: simultaneous push/pop never addresses the same FIFO entry, and the
// level qualification forbids push-when-full / pop-when-empty.
module fp_018 (
  input logic       PCLK,
  input logic       push,
  input logic       pop,
  input logic [7:0] push_data
);
  logic [1:0] rst_cnt = 2'b00;
  logic       rst_n;
  assign rst_n = (rst_cnt == 2'b10);
  always_ff @(posedge PCLK) begin
    if (rst_cnt != 2'b10) rst_cnt <= rst_cnt + 2'd1;
  end

  logic [7:0] rdata;
  logic       full;
  logic       empty;
  logic [4:0] level;
  logic [4:0] level_next;
  logic       push_ok;
  logic       pop_ok;
  logic [3:0] wr_ptr;
  logic [3:0] rd_ptr;

  formal_fifo_env u_env (
    .PCLK(PCLK), .rst_sync_n(rst_n),
    .push(push), .push_data(push_data), .pop(pop),
    .rdata(rdata), .full(full), .empty(empty),
    .level(level), .level_next(level_next),
    .push_ok(push_ok), .pop_ok(pop_ok),
    .wr_ptr(wr_ptr), .rd_ptr(rd_ptr)
  );

  always_ff @(posedge PCLK) begin
    if (rst_n) begin
      // Fundamental pointer/occupancy invariant: the 4-bit pointer difference
      // equals the low 4 bits of the 5-bit level (level 16 wraps to 0).
      assert ((wr_ptr - rd_ptr) == level[3:0]);
      if (level == 5'd0)  assert (wr_ptr == rd_ptr);
      if (level == 5'd16) assert (wr_ptr == rd_ptr);
      if (level != 5'd0 && level != 5'd16) assert (wr_ptr != rd_ptr);
      if (push_ok && pop_ok) assert (wr_ptr != rd_ptr);
      if (level == 5'd0)  assert (!pop_ok);
      if (level == 5'd16) assert (!push_ok);
      cover (push_ok && pop_ok);
      cover (level == 5'd0);
      cover (level == 5'd16);
    end
  end
endmodule
