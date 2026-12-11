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
  input  logic                 aclk,
  input  logic                 rst_ni,
  input  logic                 wr_valid,
  input  logic [ADDR_W-1:0]    wr_addr,
  input  logic [DATA_W-1:0]    wr_data,
  input  logic [STRB_W-1:0]    wr_strb,
  output logic                 wr_ready,
  output logic [1:0]           wr_resp,
  input  logic                 rd_valid,
  input  logic [ADDR_W-1:0]    rd_addr,
  output logic                 rd_ready,
  output logic [DATA_W-1:0]    rd_data,
  output logic [1:0]           rd_resp,
  input  logic [3:0]           irq_sync_i,
  output logic                 irq_o
);

  localparam logic [1:0] OKAY   = 2'b00;
  localparam logic [1:0] SLVERR = 2'b10;
  localparam logic [1:0] DECERR = 2'b11;

  localparam logic [31:0] ID_VALUE      = 32'h4158_494C;
  localparam logic [31:0] VERSION_VALUE = 32'h0001_0000;

  // Register state.
  logic [DATA_W-1:0] scratch_q;
  logic [DATA_W-1:0] scratch2_q;
  logic              ctrl_enable_q;
  logic [3:0]        irq_status_q;
  logic [3:0]        irq_enable_q;

  // IRQ input pipeline and reset arming.
  logic [3:0]        ff2_q;
  logic [3:0]        armed_q;
  logic [1:0]        arm_count_q;

  // Write decode.
  logic [2:0]        wr_word;
  logic              wr_mapped;
  logic              wr_ro;
  logic              wr_ok;

  // Read decode and mux.
  logic [2:0]        rd_word;
  logic              rd_mapped;
  logic [DATA_W-1:0] rd_data_mux;

  // IRQ set/clear arbitration.
  logic [3:0]        irq_rising;
  logic [3:0]        irq_clear;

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
  always_comb begin
    wr_resp = OKAY;
    if (!wr_mapped) begin
      wr_resp = DECERR;
    end else if (wr_ro) begin
      wr_resp = SLVERR;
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
  always_comb begin
    rd_data_mux = {DATA_W{1'b0}};
    unique case (rd_word)
      3'd0: rd_data_mux = ID_VALUE;
      3'd1: rd_data_mux = scratch_q;
      3'd2: rd_data_mux = {{(DATA_W-1){1'b0}}, ctrl_enable_q};
      3'd3: rd_data_mux = {{(DATA_W-2){1'b0}}, irq_o, ctrl_enable_q};
      3'd4: rd_data_mux = {{(DATA_W-4){1'b0}}, irq_status_q};
      3'd5: rd_data_mux = {{(DATA_W-4){1'b0}}, irq_enable_q};
      3'd6: rd_data_mux = scratch2_q;
      3'd7: rd_data_mux = VERSION_VALUE;
      default: rd_data_mux = {DATA_W{1'b0}};
    endcase
  end

  assign rd_data = rd_mapped ? rd_data_mux : {DATA_W{1'b0}};

  // Byte-wise merge: selected lanes come from wr_data, others keep old value.
  function automatic logic [DATA_W-1:0] merge_bytes(
    input logic [DATA_W-1:0] old_v,
    input logic [DATA_W-1:0] new_v,
    input logic [STRB_W-1:0] strb
  );
    logic [DATA_W-1:0] merged;
    for (int b = 0; b < STRB_W; b++) begin
      merged[8*b +: 8] = strb[b] ? new_v[8*b +: 8] : old_v[8*b +: 8];
    end
    merge_bytes = merged;
  endfunction

  /* verilator lint_off UNUSEDSIGNAL */
  // rd_valid is kept for interface symmetry and assertion hooks.  The read mux
  // is driven only by rd_addr and register state (F-018), so this sink is the
  // only consumer of the input.
  logic unused_rd_valid;
  assign unused_rd_valid = rd_valid;
  /* verilator lint_on UNUSEDSIGNAL */

  always_ff @(posedge aclk or negedge rst_ni) begin
    if (!rst_ni) begin
      scratch_q     <= {DATA_W{1'b0}};
      scratch2_q    <= {DATA_W{1'b0}};
      ctrl_enable_q <= 1'b0;
      irq_status_q  <= 4'd0;
      irq_enable_q  <= 4'd0;
      ff2_q         <= 4'd0;
      armed_q       <= 4'd0;
      arm_count_q   <= 2'd0;
    end else begin
      // ff2_q is the previous synchronized input sample used for edge detect.
      ff2_q <= irq_sync_i;

      // Global two-edge startup counter: the first two aclk edges only
      // increment; from the third edge each bit with current irq_sync_i low is
      // armed.  A bit held high through reset only blocks that bit.
      if (arm_count_q < 2'd2) begin
        arm_count_q <= arm_count_q + 2'd1;
      end else begin
        armed_q <= armed_q | ~irq_sync_i;
      end

      // W1C with set priority: (status & ~clear) | rising gives next=1 when a
      // synchronized set and a W1C clear hit the same bit on the same edge.
      irq_status_q <= (irq_status_q & ~irq_clear) | irq_rising;

      // Write side effects.  wr_ok excludes unmapped and read-only words, so
      // error writes and RO writes never modify state.  CTRL, IRQ_STATUS and
      // IRQ_ENABLE implement only byte lane 0; SCRATCH/SCRATCH2 merge bytes.
      if (wr_ok) begin
        unique case (wr_word)
          3'd1: scratch_q <= merge_bytes(scratch_q, wr_data, wr_strb);
          3'd2: begin
            if (wr_strb[0]) begin
              ctrl_enable_q <= wr_data[0];
            end
          end
          3'd4: begin
            // IRQ_STATUS is updated by the W1C equation above.
          end
          3'd5: begin
            if (wr_strb[0]) begin
              irq_enable_q <= wr_data[3:0];
            end
          end
          3'd6: scratch2_q <= merge_bytes(scratch2_q, wr_data, wr_strb);
          default: begin
            // Read-only words 0, 3 and 7 are excluded by wr_ok.
          end
        endcase
      end
    end
  end

endmodule
