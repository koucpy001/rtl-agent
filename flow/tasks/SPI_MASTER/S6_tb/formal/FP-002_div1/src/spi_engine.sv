// SPI frame engine: IDLE / ACTIVE / CS_HOLD frame FSM, 16-bit half-period
// down-counter, 4-bit half-edge counter, 8-bit TX/RX shift registers, latched
// MODE/DIV/LOOPBACK, and the registered SCLK/CS/MOSI outputs.
//
// The half-period counter is reloaded at every frame start.  A frame boundary
// is a counter reload plus a TX load / RX push, so a CS-low burst has exactly
// one SCLK half-period between the last edge of one frame and the first edge of
// the next (F-022, S2-A2).
//
// Naming note: fsm.md and coding_plan.md call the CS-hold terminal count
// half_tick_h; microarch.md 4.4 uses half_tick_hold for the same signal.  This
// implementation uses half_tick_h.  The combinational signal that fsm.md calls
// "continue" is named continue_run here because "continue" is a SystemVerilog
// keyword.
module spi_engine #(
  parameter int DIV_W  = 16,
  parameter int DATA_W = 8
) (
  input  logic                 PCLK,
  input  logic                 rst_sync_n,

  input  logic                 cfg_enable,
  input  logic [1:0]           cfg_mode,
  input  logic                 cfg_loopback,
  input  logic [DIV_W-1:0]     cfg_div,

  input  logic                 apb_ctrl_wr,
  input  logic [3:0]           apb_ctrl_wdata,
  input  logic                 apb_div_wr,
  input  logic [DIV_W-1:0]     apb_div_wdata,

  input  logic [DATA_W-1:0]    tx_rdata,
  input  logic                 tx_empty,
  input  logic                 spi_miso,

  output logic                 spi_sclk,
  output logic                 spi_cs_n,
  output logic                 spi_mosi,
  output logic                 busy,
  output logic                 tx_pop,
  output logic                 frame_complete,
  output logic [DATA_W-1:0]    rx_push_data
);

  localparam logic [1:0] ST_IDLE    = 2'b00;
  localparam logic [1:0] ST_ACTIVE  = 2'b01;
  localparam logic [1:0] ST_CS_HOLD = 2'b10;

  logic [1:0]           state;
  logic [1:0]           state_next;

  logic [DIV_W-1:0]     div_cnt;
  logic [DIV_W-1:0]     div_q;
  logic [3:0]           half_edge;
  logic [DATA_W-1:0]    tx_shift;
  logic [DATA_W-1:0]    rx_shift;
  /* verilator lint_off UNUSEDSIGNAL */
  // mode_q[1] is the latched CPOL.  It is intentionally not read directly in
  // an expression: spi_sclk uses the registered sclk_q per coding_plan.md 5.4,
  // and the bit is retained as part of the latched MODE field for FP-015.
  logic [1:0]           mode_q;
  /* verilator lint_on UNUSEDSIGNAL */
  logic                 loopback_q;
  logic                 sclk_q;
  logic                 mosi_q;
  logic                 cs_n_q;

  logic                 enable_eff;
  logic                 start;
  logic                 continue_run;
  logic [1:0]           mode_eff;
  logic                 cpol_eff;
  logic                 cpha_eff;
  logic                 loopback_eff;
  logic [DIV_W-1:0]     div_eff;

  logic                 half_tick;
  logic                 half_tick_h;
  logic                 last_edge;
  logic                 is_sample;
  logic                 is_shift;
  logic                 tx_shift_en;
  logic                 miso_sel;
  logic [DATA_W-1:0]    rx_byte_next;

  // ---------------------------------------------------------------------
  // Combinational control and edge decode
  // ---------------------------------------------------------------------
  always_comb begin
    state_next     = state;
    enable_eff     = 1'b0;
    start          = 1'b0;
    continue_run   = 1'b0;
    mode_eff       = 2'b00;
    cpol_eff       = 1'b0;
    cpha_eff       = 1'b0;
    loopback_eff   = 1'b0;
    div_eff        = {DIV_W{1'b0}};
    half_tick      = 1'b0;
    half_tick_h    = 1'b0;
    last_edge      = 1'b0;
    is_sample      = 1'b0;
    is_shift       = 1'b0;
    tx_shift_en    = 1'b0;
    miso_sel       = 1'b0;
    rx_byte_next   = {DATA_W{1'b0}};
    frame_complete = 1'b0;
    tx_pop         = 1'b0;

    // Same-cycle APB priority at a frame boundary (G2-R1).
    enable_eff   = apb_ctrl_wr ? apb_ctrl_wdata[0]   : cfg_enable;
    mode_eff     = apb_ctrl_wr ? apb_ctrl_wdata[2:1] : cfg_mode;
    cpol_eff     = mode_eff[1];
    cpha_eff     = mode_eff[0];
    loopback_eff = apb_ctrl_wr ? apb_ctrl_wdata[3]   : cfg_loopback;
    div_eff      = apb_div_wr  ? apb_div_wdata        : cfg_div;

    start        = (state == ST_IDLE) && enable_eff && !tx_empty;
    continue_run = enable_eff && !tx_empty;

    half_tick   = (state == ST_ACTIVE) && (div_cnt == {DIV_W{1'b0}});
    half_tick_h = (state == ST_CS_HOLD) && (div_cnt == {DIV_W{1'b0}});
    last_edge   = (half_edge == 4'hF);

    is_sample = (half_edge[0] == mode_q[0]);
    is_shift  = ~is_sample;

    tx_shift_en = is_shift
                  && !((mode_q[0] == 1'b1) && (half_edge == 4'h0))
                  && !((mode_q[0] == 1'b0) && (half_edge == 4'hF));

    frame_complete = (state == ST_ACTIVE) && half_tick && last_edge;
    tx_pop         = start || (frame_complete && continue_run);

    miso_sel     = loopback_q ? mosi_q : spi_miso;
    rx_byte_next = is_sample ? {rx_shift[DATA_W-2:0], miso_sel} : rx_shift;

    case (state)
      ST_IDLE: begin
        state_next = start ? ST_ACTIVE : ST_IDLE;
      end
      ST_ACTIVE: begin
        if (half_tick && last_edge) begin
          state_next = continue_run ? ST_ACTIVE : ST_CS_HOLD;
        end else begin
          state_next = ST_ACTIVE;
        end
      end
      ST_CS_HOLD: begin
        state_next = half_tick_h ? ST_IDLE : ST_CS_HOLD;
      end
      default: begin
        state_next = ST_IDLE;
      end
    endcase
  end

  // ---------------------------------------------------------------------
  // State register
  // ---------------------------------------------------------------------
  always_ff @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      state <= ST_IDLE;
    end else begin
      state <= state_next;
    end
  end

  // ---------------------------------------------------------------------
  // Half-period counter
  // ---------------------------------------------------------------------
  always_ff @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      div_cnt <= {DIV_W{1'b0}};
    end else if (start) begin
      div_cnt <= div_eff;
    end else if (state == ST_ACTIVE) begin
      if (half_tick) begin
        if (last_edge && continue_run) begin
          div_cnt <= div_eff;
        end else begin
          div_cnt <= div_q;
        end
      end else begin
        div_cnt <= div_cnt - 16'd1;
      end
    end else if (state == ST_CS_HOLD) begin
      if (half_tick_h) begin
        div_cnt <= {DIV_W{1'b0}};
      end else begin
        div_cnt <= div_cnt - 16'd1;
      end
    end else begin
      div_cnt <= {DIV_W{1'b0}};
    end
  end

  // ---------------------------------------------------------------------
  // Half-edge counter
  // ---------------------------------------------------------------------
  always_ff @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      half_edge <= 4'h0;
    end else if (start) begin
      half_edge <= 4'h0;
    end else if (state == ST_ACTIVE) begin
      if (half_tick) begin
        half_edge <= half_edge + 4'd1;
      end
    end else begin
      half_edge <= 4'h0;
    end
  end

  // ---------------------------------------------------------------------
  // TX shift register
  // ---------------------------------------------------------------------
  always_ff @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      tx_shift <= {DATA_W{1'b0}};
    end else if (start) begin
      tx_shift <= tx_rdata;
    end else if (state == ST_ACTIVE) begin
      if (half_tick && last_edge && continue_run) begin
        tx_shift <= tx_rdata;
      end else if (half_tick && tx_shift_en) begin
        tx_shift <= {tx_shift[DATA_W-2:0], 1'b0};
      end
    end
  end

  // ---------------------------------------------------------------------
  // MOSI output register
  // ---------------------------------------------------------------------
  always_ff @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      mosi_q <= 1'b0;
    end else if (start || (state == ST_ACTIVE && half_tick && last_edge && continue_run)) begin
      if (!cpha_eff) begin
        mosi_q <= tx_rdata[DATA_W-1];
      end
    end else if (state == ST_ACTIVE && half_tick &&
                 (mode_q[0] == 1'b1) && (half_edge == 4'h0)) begin
      mosi_q <= tx_shift[DATA_W-1];
    end else if (state == ST_ACTIVE && half_tick && tx_shift_en) begin
      mosi_q <= tx_shift[DATA_W-2];
    end else if (state == ST_CS_HOLD && half_tick_h) begin
      mosi_q <= 1'b0;
    end
  end

  // ---------------------------------------------------------------------
  // RX shift register
  // ---------------------------------------------------------------------
  always_ff @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      rx_shift <= {DATA_W{1'b0}};
    end else if (start) begin
      rx_shift <= {DATA_W{1'b0}};
    end else if (state == ST_ACTIVE && half_tick && last_edge && continue_run) begin
      rx_shift <= {DATA_W{1'b0}};
    end else if (state == ST_ACTIVE && half_tick && is_sample) begin
      rx_shift <= {rx_shift[DATA_W-2:0], miso_sel};
    end
  end

  // ---------------------------------------------------------------------
  // Latched frame configuration
  // ---------------------------------------------------------------------
  always_ff @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      mode_q     <= 2'b00;
      div_q      <= {DIV_W{1'b0}};
      loopback_q <= 1'b0;
    end else if (start || (state == ST_ACTIVE && half_tick && last_edge && continue_run)) begin
      mode_q     <= mode_eff;
      div_q      <= div_eff;
      loopback_q <= loopback_eff;
    end
  end

  // ---------------------------------------------------------------------
  // SCLK register
  // ---------------------------------------------------------------------
  always_ff @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      sclk_q <= 1'b0;
    end else if (start) begin
      sclk_q <= cpol_eff;
    end else if (state == ST_ACTIVE && half_tick && last_edge && continue_run) begin
      sclk_q <= cpol_eff;
    end else if (state == ST_ACTIVE && half_tick) begin
      sclk_q <= ~sclk_q;
    end
  end

  // ---------------------------------------------------------------------
  // Registered CS output (Moore decode of the next state)
  // ---------------------------------------------------------------------
  always_ff @(posedge PCLK or negedge rst_sync_n) begin
    if (!rst_sync_n) begin
      cs_n_q <= 1'b1;
    end else begin
      cs_n_q <= (state_next == ST_IDLE);
    end
  end

  // ---------------------------------------------------------------------
  // Continuous outputs
  // ---------------------------------------------------------------------
  assign busy      = (state != ST_IDLE);
  assign spi_sclk  = (state == ST_IDLE) ? cfg_mode[1] : sclk_q;
  assign spi_cs_n  = cs_n_q;
  assign spi_mosi  = mosi_q;
  assign rx_push_data = rx_byte_next;

endmodule
