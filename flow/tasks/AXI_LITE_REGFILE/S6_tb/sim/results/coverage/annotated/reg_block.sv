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
 705570   input  logic                 aclk,
 001356   input  logic                 rst_ni,
 109938   input  logic                 wr_valid,
 102982   input  logic [ADDR_W-1:0]    wr_addr,
 055186   input  logic [DATA_W-1:0]    wr_data,
 107434   input  logic [STRB_W-1:0]    wr_strb,
 001356   output logic                 wr_ready,
 105936   output logic [1:0]           wr_resp,
 116928   input  logic                 rd_valid,
 005888   input  logic [ADDR_W-1:0]    rd_addr,
 001356   output logic                 rd_ready,
 004160   output logic [DATA_W-1:0]    rd_data,
 001032   output logic [1:0]           rd_resp,
 015372   input  logic [3:0]           irq_sync_i,
 000274   output logic                 irq_o
        );
        
          localparam logic [1:0] OKAY   = 2'b00;
          localparam logic [1:0] SLVERR = 2'b10;
          localparam logic [1:0] DECERR = 2'b11;
        
          localparam logic [31:0] ID_VALUE      = 32'h4158_494C;
          localparam logic [31:0] VERSION_VALUE = 32'h0001_0000;
        
          // Register state.
 048718   logic [DATA_W-1:0] scratch_q;
 000590   logic [DATA_W-1:0] scratch2_q;
 000554   logic              ctrl_enable_q;
 000686   logic [3:0]        irq_status_q;
 000600   logic [3:0]        irq_enable_q;
        
          // IRQ input pipeline and reset arming.
 015372   logic [3:0]        ff2_q;
 001352   logic [3:0]        armed_q;
 001356   logic [1:0]        arm_count_q;
        
          // Write decode.
 102982   logic [2:0]        wr_word;
 001978   logic              wr_mapped;
 106544   logic              wr_ro;
 105690   logic              wr_ok;
        
          // Read decode and mux.
 005888   logic [2:0]        rd_word;
 001274   logic              rd_mapped;
 004302   logic [DATA_W-1:0] rd_data_mux;
        
          // IRQ set/clear arbitration.
 015266   logic [3:0]        irq_rising;
 000596   logic [3:0]        irq_clear;
        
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
 4235352   always_comb begin
 4235352     wr_resp = OKAY;
 014880     if (!wr_mapped) begin
 014880       wr_resp = DECERR;
 3525652     end else if (wr_ro) begin
 3525652       wr_resp = SLVERR;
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
 4236466   always_comb begin
 4236466     rd_data_mux = {DATA_W{1'b0}};
 4236466     unique case (rd_word)
 2782472       3'd0: rd_data_mux = ID_VALUE;
 120162       3'd1: rd_data_mux = scratch_q;
 103908       3'd2: rd_data_mux = {{(DATA_W-1){1'b0}}, ctrl_enable_q};
 081424       3'd3: rd_data_mux = {{(DATA_W-2){1'b0}}, irq_o, ctrl_enable_q};
 389304       3'd4: rd_data_mux = {{(DATA_W-4){1'b0}}, irq_status_q};
 100244       3'd5: rd_data_mux = {{(DATA_W-4){1'b0}}, irq_enable_q};
 107340       3'd6: rd_data_mux = scratch2_q;
 551612       3'd7: rd_data_mux = VERSION_VALUE;
%000000       default: rd_data_mux = {DATA_W{1'b0}};
            endcase
          end
        
          assign rd_data = rd_mapped ? rd_data_mux : {DATA_W{1'b0}};
        
          // Byte-wise merge: selected lanes come from wr_data, others keep old value.
 100348   function automatic logic [DATA_W-1:0] merge_bytes(
            input logic [DATA_W-1:0] old_v,
            input logic [DATA_W-1:0] new_v,
            input logic [STRB_W-1:0] strb
          );
 100348     logic [DATA_W-1:0] merged;
 401392     for (int b = 0; b < STRB_W; b++) begin
 401392       merged[8*b +: 8] = strb[b] ? new_v[8*b +: 8] : old_v[8*b +: 8];
            end
 100348     merge_bytes = merged;
          endfunction
        
          /* verilator lint_off UNUSEDSIGNAL */
          // rd_valid is kept for interface symmetry and assertion hooks.  The read mux
          // is driven only by rd_addr and register state (F-018), so this sink is the
          // only consumer of the input.
 116928   logic unused_rd_valid;
          assign unused_rd_valid = rd_valid;
          /* verilator lint_on UNUSEDSIGNAL */
        
 706684   always_ff @(posedge aclk or negedge rst_ni) begin
 698790     if (!rst_ni) begin
 007894       scratch_q     <= {DATA_W{1'b0}};
 007894       scratch2_q    <= {DATA_W{1'b0}};
 007894       ctrl_enable_q <= 1'b0;
 007894       irq_status_q  <= 4'd0;
 007894       irq_enable_q  <= 4'd0;
 007894       ff2_q         <= 4'd0;
 007894       armed_q       <= 4'd0;
 007894       arm_count_q   <= 2'd0;
 698790     end else begin
              // ff2_q is the previous synchronized input sample used for edge detect.
 698790       ff2_q <= irq_sync_i;
        
              // Global two-edge startup counter: the first two aclk edges only
              // increment; from the third edge each bit with current irq_sync_i low is
              // armed.  A bit held high through reset only blocks that bit.
 696082       if (arm_count_q < 2'd2) begin
 002708         arm_count_q <= arm_count_q + 2'd1;
 696082       end else begin
 696082         armed_q <= armed_q | ~irq_sync_i;
              end
        
              // W1C with set priority: (status & ~clear) | rising gives next=1 when a
              // synchronized set and a W1C clear hit the same bit on the same edge.
 698790       irq_status_q <= (irq_status_q & ~irq_clear) | irq_rising;
        
              // Write side effects.  wr_ok excludes unmapped and read-only words, so
              // error writes and RO writes never modify state.  CTRL, IRQ_STATUS and
              // IRQ_ENABLE implement only byte lane 0; SCRATCH/SCRATCH2 merge bytes.
 593102       if (wr_ok) begin
 105688         unique case (wr_word)
 098366           3'd1: scratch_q <= merge_bytes(scratch_q, wr_data, wr_strb);
 001880           3'd2: begin
 001516             if (wr_strb[0]) begin
 001516               ctrl_enable_q <= wr_data[0];
                    end
                  end
 001446           3'd4: begin
                    // IRQ_STATUS is updated by the W1C equation above.
                  end
 002014           3'd5: begin
 001674             if (wr_strb[0]) begin
 001674               irq_enable_q <= wr_data[3:0];
                    end
                  end
 001982           3'd6: scratch2_q <= merge_bytes(scratch2_q, wr_data, wr_strb);
%000000           default: begin
                    // Read-only words 0, 3 and 7 are excluded by wr_ok.
                  end
                endcase
              end
            end
          end
        
        endmodule
        
