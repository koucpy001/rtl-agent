// Two-flop synchronizer for an asynchronous level or bus input.
//
// Both stages carry ASYNC_REG so physical tools keep them adjacent.  There is
// no combinational logic between the stages and q_o is driven by the second
// stage only.  Reset is asynchronous assert; the reset source (reset_sync) is
// already synchronously released in the aclk domain.
module sync2_ff #(
  parameter int WIDTH = 1
) (
  input  logic             clk_i,
  input  logic             rst_ni,
  input  logic [WIDTH-1:0] d_i,
  output logic [WIDTH-1:0] q_o
);

  (* ASYNC_REG = "TRUE" *) logic [WIDTH-1:0] ff1_q;
  (* ASYNC_REG = "TRUE" *) logic [WIDTH-1:0] ff2_q;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      ff1_q <= {WIDTH{1'b0}};
      ff2_q <= {WIDTH{1'b0}};
    end else begin
      ff1_q <= d_i;
      ff2_q <= ff1_q;
    end
  end

  assign q_o = ff2_q;

endmodule
