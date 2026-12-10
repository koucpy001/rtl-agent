//      // verilator_coverage annotation
        // 16 x 8 circular flop-based FIFO with 4-bit pointers and a 5-bit exact level
        // counter.  Read data is combinational; there is no registered read and no RAM
        // macro.  Push/pop qualification uses the occupancy at the start of the cycle
        // (S2-A1), so there is no push/pop bypass.
        //
        // Reset clears the pointers, the level, and the data array (G2-R4).  There is
        // no flush input: only reset clears the FIFO (F-032).
        module spi_fifo #(
          parameter int DW      = 8,
          parameter int DEPTH   = 16,
          parameter int PTR_W   = 4,
          parameter int LEVEL_W = 5
        ) (
 3371234   input  logic                 PCLK,
 000408   input  logic                 rst_sync_n,
 001450   input  logic                 push,
 001762   input  logic [DW-1:0]        push_data,
 001035   input  logic                 pop,
 000547   output logic [DW-1:0]        rdata,
 000052   output logic                 full,
 000392   output logic                 empty,
 001252   output logic [LEVEL_W-1:0]   level,
 002145   output logic [LEVEL_W-1:0]   level_next,
 001436   output logic                 push_ok,
 001012   output logic                 pop_ok
        );
        
          // DEPTH is fixed at 16 by F-027; keep the full-level constant 5 bits wide.
          localparam logic [LEVEL_W-1:0] FULL_LEVEL = 5'd16;
          localparam logic [LEVEL_W-1:0] ZERO_LEVEL = {LEVEL_W{1'b0}};
        
~000204   logic [DW-1:0]      mem [0:DEPTH-1];
 000818   logic [PTR_W-1:0]   wr_ptr;
 000578   logic [PTR_W-1:0]   rd_ptr;
 001252   logic [LEVEL_W-1:0] level_q;
        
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
        
 3371640   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 3368840     if (!rst_sync_n) begin
 002800       wr_ptr  <= {PTR_W{1'b0}};
 002800       rd_ptr  <= {PTR_W{1'b0}};
 002800       level_q <= {LEVEL_W{1'b0}};
 044800       for (i = 0; i < DEPTH; i = i + 1) begin
 044800         mem[i] <= {DW{1'b0}};
              end
 3368840     end else begin
 3367406       if (push_ok) begin
 001434         mem[wr_ptr] <= push_data;
 001434         wr_ptr      <= wr_ptr + 4'd1;
              end
 3367832       if (pop_ok) begin
 001008         rd_ptr <= rd_ptr + 4'd1;
              end
 3368840       level_q <= level_next;
            end
          end
        
        endmodule
        
