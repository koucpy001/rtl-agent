// Verilog-2001 port of the signed-off SPI_MASTER spi_fifo.sv.
// Mechanical syntax translation only: module name, ports, parameters, FIFO
// policy, reset values, and pre-cycle push/pop qualification are unchanged.
//
// 16 x 8 circular flop-based FIFO with 4-bit pointers and a 5-bit exact level
// counter.  Read data is combinational; there is no registered read and no RAM
// macro.  Push/pop qualification uses the occupancy at the start of the cycle
// (S2-A1), so there is no push/pop bypass.
//
// Reset clears the pointers, the level, and the data array (G2-R4).  There is
// no flush input: only reset clears the FIFO (F-032).
module spi_fifo #(
  parameter DW      = 8,
  parameter DEPTH   = 16,
  parameter PTR_W   = 4,
  parameter LEVEL_W = 5
) (
  input  wire                 PCLK,
  input  wire                 rst_sync_n,
  input  wire                 push,
  input  wire [DW-1:0]        push_data,
  input  wire                 pop,
  output wire [DW-1:0]        rdata,
  output wire                 full,
  output wire                 empty,
  output wire [LEVEL_W-1:0]   level,
  output wire [LEVEL_W-1:0]   level_next,
  output wire                 push_ok,
  output wire                 pop_ok
);

  // DEPTH is fixed at 16 by F-027; keep the full-level constant 5 bits wide.
  localparam [LEVEL_W-1:0] FULL_LEVEL = 5'd16;
  localparam [LEVEL_W-1:0] ZERO_LEVEL = {LEVEL_W{1'b0}};

  reg [DW-1:0]      mem [0:DEPTH-1];
  reg [PTR_W-1:0]   wr_ptr;
  reg [PTR_W-1:0]   rd_ptr;
  reg [LEVEL_W-1:0] level_q;

  integer i;

  // Pre-cycle occupancy policy: both qualifications use level_q as sampled at
  // the start of the cycle.
  assign push_ok    = rst_sync_n && push && (level_q != FULL_LEVEL);
  assign pop_ok     = rst_sync_n && pop  && (level_q != ZERO_LEVEL);
  assign level_next = level_q + (push_ok ? 5'd1 : 5'd0)
                              - (pop_ok  ? 5'd1 : 5'd0);
  assign full       = (level_q == FULL_LEVEL);
  assign empty      = (level_q == ZERO_LEVEL);
  assign level      = level_q;
  assign rdata      = mem[rd_ptr];

  always @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      wr_ptr  <= {PTR_W{1'b0}};
      rd_ptr  <= {PTR_W{1'b0}};
      level_q <= {LEVEL_W{1'b0}};
      for (i = 0; i < DEPTH; i = i + 1) begin
        mem[i] <= {DW{1'b0}};
      end
    end else begin
      if (push_ok) begin
        mem[wr_ptr] <= push_data;
        wr_ptr      <= wr_ptr + 4'd1;
      end
      if (pop_ok) begin
        rd_ptr <= rd_ptr + 4'd1;
      end
      level_q <= level_next;
    end
  end

endmodule
