// FP-006: exact 5-bit FIFO level invariant and full/empty decode.
module fp_006 (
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
      assert (level <= 5'd16);
      assert (level_next == (level + (push_ok ? 5'd1 : 5'd0)
                                  - (pop_ok  ? 5'd1 : 5'd0)));
      assert (full  == (level == 5'd16));
      assert (empty == (level == 5'd0));
      cover (level == 5'd0);
      cover (level == 5'd16);
      cover (push_ok && pop_ok);
    end
  end
endmodule
