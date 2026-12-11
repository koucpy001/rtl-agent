//      // verilator_coverage annotation
        // Register block: address decode, register state, read mux, byte merge, W1C,
        // IRQ synchronizer second-stage edge detect, per-bit reset arming, and the
        // combinational interrupt output.
        //
        // The block has no AXI handshake state.  A write request is presented as a
        // same-cycle wr_valid pulse at the side-effect edge T; a read request is
        // presented one cycle after the AR handshake (T+1) with rd_addr held at the
        // captured address.  The read mux depends only on rd_addr and register state,
        // which gives read-after-write at the AR edge: a T write is visible to the T+1
        // data sample, while a T+1 write is pre-edge for that sample.
        module reg_block #(
          parameter int ADDR_W = 12,
          parameter int DATA_W = 32,
          parameter int STRB_W = 4
        ) (
 352785   input  logic                 aclk,
 000678   input  logic                 rst_ni,
 054969   input  logic                 wr_valid,
 051491   input  logic [ADDR_W-1:0]    wr_addr,
 027593   input  logic [DATA_W-1:0]    wr_data,
 053717   input  logic [STRB_W-1:0]    wr_strb,
 000678   output logic                 wr_ready,
 052968   output logic [1:0]           wr_resp,
 058464   input  logic                 rd_valid,
 002944   input  logic [ADDR_W-1:0]    rd_addr,
 000678   output logic                 rd_ready,
 002080   output logic [DATA_W-1:0]    rd_data,
 000516   output logic [1:0]           rd_resp,
 007686   input  logic [3:0]           irq_sync_i,
 000137   output logic                 irq_o
        );
        
          localparam logic [1:0] OKAY   = 2'b00;
          localparam logic [1:0] SLVERR = 2'b10;
          localparam logic [1:0] DECERR = 2'b11;
        
          localparam logic [31:0] ID_VALUE      = 32'h4158_494C;
          localparam logic [31:0] VERSION_VALUE = 32'h0001_0000;
        
          // Register state.
 024359   logic [DATA_W-1:0] scratch_q;
 000295   logic [DATA_W-1:0] scratch2_q;
 000277   logic              ctrl_enable_q;
 000343   logic [3:0]        irq_status_q;
 000300   logic [3:0]        irq_enable_q;
        
          // IRQ input pipeline and reset arming.
 007686   logic [3:0]        ff2_q;
 000676   logic [3:0]        armed_q;
 000678   logic [1:0]        arm_count_q;
        
          // Write decode.
 051491   logic [2:0]        wr_word;
 000989   logic              wr_mapped;
 053272   logic              wr_ro;
 052845   logic              wr_ok;
        
          // Read decode and mux.
 002944   logic [2:0]        rd_word;
 000637   logic              rd_mapped;
 002151   logic [DATA_W-1:0] rd_data_mux;
        
          // IRQ set/clear arbitration.
 007633   logic [3:0]        irq_rising;
 000298   logic [3:0]        irq_clear;
        
          // The register block accepts every request; there are no wait states.
          assign wr_ready = rst_ni;
          assign rd_ready = rst_ni;
        
          // Independent write and read decodes.  Both require a word-aligned address
          // in the implemented 0x000..0x01C window; no aliasing outside it.
          assign wr_word   = wr_addr[4:2];
          assign wr_mapped = (wr_addr[ADDR_W-1:5] == {ADDR_W-5{1'b0}}) &&
                             (wr_addr[1:0] == 2'b00);
          assign wr_ro     = (wr_word == 3'd0) || (wr_word == 3'd3) ||
                             (wr_word == 3'd7);
          assign wr_ok     = wr_valid & wr_ready & wr_mapped & ~wr_ro;
        
          assign rd_word   = rd_addr[4:2];
          assign rd_mapped = (rd_addr[ADDR_W-1:5] == {ADDR_W-5{1'b0}}) &&
                             (rd_addr[1:0] == 2'b00);
        
          // Address error has priority over the read-only write error (F-027).
 2117676   always_comb begin
 2117676     wr_resp = OKAY;
 007440     if (!wr_mapped) begin
 007440       wr_resp = DECERR;
 1762826     end else if (wr_ro) begin
 1762826       wr_resp = SLVERR;
            end
          end
        
          assign rd_resp = rd_mapped ? OKAY : DECERR;
        
          // IRQ edge detect and W1C clear mask.  irq_clear is active only for a
          // successful IRQ_STATUS write with byte lane 0 selected.
          assign irq_rising = irq_sync_i & ~ff2_q & armed_q;
          assign irq_clear  = (wr_ok && (wr_word == 3'd4) && wr_strb[0])
                              ? wr_data[3:0] : 4'd0;
        
          // irq_o is combinational; IRQ_ENABLE masks only this output, never the
          // sticky status set path.
          assign irq_o = rst_ni && (|(irq_status_q & irq_enable_q));
        
          // Read mux depends only on rd_addr and current register state.
 2118233   always_comb begin
 2118233     rd_data_mux = {DATA_W{1'b0}};
 2118233     unique case (rd_word)
 1391236       3'd0: rd_data_mux = ID_VALUE;
 060081       3'd1: rd_data_mux = scratch_q;
 051954       3'd2: rd_data_mux = {{(DATA_W-1){1'b0}}, ctrl_enable_q};
 040712       3'd3: rd_data_mux = {{(DATA_W-2){1'b0}}, irq_o, ctrl_enable_q};
 194652       3'd4: rd_data_mux = {{(DATA_W-4){1'b0}}, irq_status_q};
 050122       3'd5: rd_data_mux = {{(DATA_W-4){1'b0}}, irq_enable_q};
 053670       3'd6: rd_data_mux = scratch2_q;
 275806       3'd7: rd_data_mux = VERSION_VALUE;
%000000       default: rd_data_mux = {DATA_W{1'b0}};
            endcase
          end
        
          assign rd_data = rd_mapped ? rd_data_mux : {DATA_W{1'b0}};
        
          // Byte-wise merge: selected lanes come from wr_data, others keep old value.
 050174   function automatic logic [DATA_W-1:0] merge_bytes(
            input logic [DATA_W-1:0] old_v,
            input logic [DATA_W-1:0] new_v,
            input logic [STRB_W-1:0] strb
          );
 050174     logic [DATA_W-1:0] merged;
 200696     for (int b = 0; b < STRB_W; b++) begin
 200696       merged[8*b +: 8] = strb[b] ? new_v[8*b +: 8] : old_v[8*b +: 8];
            end
 050174     merge_bytes = merged;
          endfunction
        
          /* verilator lint_off UNUSEDSIGNAL */
          // rd_valid is kept for interface symmetry and assertion hooks.  The read mux
          // is driven only by rd_addr and register state (F-018), so this sink is the
          // only consumer of the input.
 058464   logic unused_rd_valid;
          assign unused_rd_valid = rd_valid;
          /* verilator lint_on UNUSEDSIGNAL */
        
 353342   always_ff @(posedge aclk or negedge rst_ni) begin
 349395     if (!rst_ni) begin
 003947       scratch_q     <= {DATA_W{1'b0}};
 003947       scratch2_q    <= {DATA_W{1'b0}};
 003947       ctrl_enable_q <= 1'b0;
 003947       irq_status_q  <= 4'd0;
 003947       irq_enable_q  <= 4'd0;
 003947       ff2_q         <= 4'd0;
 003947       armed_q       <= 4'd0;
 003947       arm_count_q   <= 2'd0;
 349395     end else begin
              // ff2_q is the previous synchronized input sample used for edge detect.
 349395       ff2_q <= irq_sync_i;
        
              // Global two-edge startup counter: the first two aclk edges only
              // increment; from the third edge each bit with current irq_sync_i low is
              // armed.  A bit held high through reset only blocks that bit.
 348041       if (arm_count_q < 2'd2) begin
 001354         arm_count_q <= arm_count_q + 2'd1;
 348041       end else begin
 348041         armed_q <= armed_q | ~irq_sync_i;
              end
        
              // W1C with set priority: (status & ~clear) | rising gives next=1 when a
              // synchronized set and a W1C clear hit the same bit on the same edge.
 349395       irq_status_q <= (irq_status_q & ~irq_clear) | irq_rising;
        
              // Write side effects.  wr_ok excludes unmapped and read-only words, so
              // error writes and RO writes never modify state.  CTRL, IRQ_STATUS and
              // IRQ_ENABLE implement only byte lane 0; SCRATCH/SCRATCH2 merge bytes.
 296551       if (wr_ok) begin
 052844         unique case (wr_word)
 049183           3'd1: scratch_q <= merge_bytes(scratch_q, wr_data, wr_strb);
 000940           3'd2: begin
 000758             if (wr_strb[0]) begin
 000758               ctrl_enable_q <= wr_data[0];
                    end
                  end
 000723           3'd4: begin
                    // IRQ_STATUS is updated by the W1C equation above.
                  end
 001007           3'd5: begin
 000837             if (wr_strb[0]) begin
 000837               irq_enable_q <= wr_data[3:0];
                    end
                  end
 000991           3'd6: scratch2_q <= merge_bytes(scratch2_q, wr_data, wr_strb);
%000000           default: begin
                    // Read-only words 0, 3 and 7 are excluded by wr_ok.
                  end
                endcase
              end
            end
          end
        
        endmodule
        
