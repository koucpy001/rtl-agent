// Verilog-2001 port of the signed-off SPI_MASTER spi_reset_sync.sv.
// Mechanical syntax translation only: module name, ports, parameter, reset
// values, and async-assert / sync-deassert behavior are unchanged.
//
// Two-flop asynchronous-assert / synchronous-deassert reset synchronizer.
//
// PRESETn clears the shift register asynchronously.  The released reset
// (rst_sync_n) is the last stage, so every flop in the block sees an
// asynchronous assertion and a synchronous deassertion to PCLK.
//
// STAGES is fixed at 2 by the microarchitecture (G2-R3); the parameter exists
// only to keep the structure explicit.  Do not set it to 1.
module spi_reset_sync #(
  parameter STAGES = 2
) (
  input  wire PCLK,
  input  wire PRESETn,
  output wire rst_sync_n
);

  reg [STAGES-1:0] sync_q;

  /* verilator lint_off SYNCASYNCNET */
  // The shift-register flops are intentionally asynchronously cleared by
  // PRESETn and synchronously shifted by PCLK.  This is the required
  // async-assert / sync-deassert reset synchronizer (G2-R3), not a CDC path.
  always @(posedge PCLK or negedge PRESETn) begin
    if (!PRESETn) begin
      sync_q <= {STAGES{1'b0}};
    end else begin
      sync_q <= {sync_q[STAGES-2:0], 1'b1};
    end
  end
  /* verilator lint_on SYNCASYNCNET */

  assign rst_sync_n = sync_q[STAGES-1];

endmodule
