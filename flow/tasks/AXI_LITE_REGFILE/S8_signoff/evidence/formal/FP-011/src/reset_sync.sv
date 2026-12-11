// Two-flop asynchronous-assert / synchronous-release reset synchronizer.
//
// arst_ni asynchronously clears both stages.  When arst_ni is high, q1_q is
// loaded with 1 on the first aclk edge and q2_q follows on the second edge, so
// rst_ni is released exactly two aclk edges after asynchronous reset assertion
// ends.  q1_q/q2_q are not re-used as a generic CDC synchronizer and contain no
// combinational logic between stages.
module reset_sync (
  input  logic clk_i,
  input  logic arst_ni,
  output logic rst_ni
);

  (* ASYNC_REG = "TRUE" *) logic q1_q;
  (* ASYNC_REG = "TRUE" *) logic q2_q;

  always_ff @(posedge clk_i or negedge arst_ni) begin
    if (!arst_ni) begin
      q1_q <= 1'b0;
      q2_q <= 1'b0;
    end else begin
      q1_q <= 1'b1;
      q2_q <= q1_q;
    end
  end

  assign rst_ni = q2_q;

endmodule
