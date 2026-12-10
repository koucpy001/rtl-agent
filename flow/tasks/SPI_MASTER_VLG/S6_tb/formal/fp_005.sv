// FP-005: FIFO push/pop qualification (no overwrite of unread data, no
// underflow pop).
module fp_005 (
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
  logic [7:0] prev_rdata;
  logic [3:0] prev_rd_ptr;
  logic       underflow_q;
  logic [3:0] rd_ptr_q;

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
      if (push && full) assert (!push_ok);
      if (pop && empty) begin
        assert (!pop_ok);
      end
      // Next-cycle check: an ignored underflow pop must not advance rd_ptr.
      if (underflow_q) assert (rd_ptr == rd_ptr_q);
      if (push_ok) assert (!full);
      if (pop_ok) assert (!empty);
      cover (full && push);
      cover (empty && pop);
      cover (push_ok && !full);
      cover (pop_ok && !empty);
    end
    prev_rdata <= rdata;
    prev_rd_ptr <= rd_ptr;
    underflow_q <= rst_n && pop && empty;
    rd_ptr_q <= rd_ptr;
  end
endmodule
