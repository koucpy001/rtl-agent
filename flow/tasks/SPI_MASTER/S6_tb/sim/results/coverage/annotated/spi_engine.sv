//      // verilator_coverage annotation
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
 1685617   input  logic                 PCLK,
 000204   input  logic                 rst_sync_n,
        
 000174   input  logic                 cfg_enable,
 000037   input  logic [1:0]           cfg_mode,
 000160   input  logic                 cfg_loopback,
~000087   input  logic [DIV_W-1:0]     cfg_div,
        
 000374   input  logic                 apb_ctrl_wr,
 000588   input  logic [3:0]           apb_ctrl_wdata,
 000165   input  logic                 apb_div_wr,
 000588   input  logic [DIV_W-1:0]     apb_div_wdata,
        
 000342   input  logic [DATA_W-1:0]    tx_rdata,
 000218   input  logic                 tx_empty,
 000297   input  logic                 spi_miso,
        
 005320   output logic                 spi_sclk,
 000184   output logic                 spi_cs_n,
 001200   output logic                 spi_mosi,
 000183   output logic                 busy,
 000680   output logic                 tx_pop,
 000658   output logic                 frame_complete,
 001174   output logic [DATA_W-1:0]    rx_push_data
        );
        
          localparam logic [1:0] ST_IDLE    = 2'b00;
          localparam logic [1:0] ST_ACTIVE  = 2'b01;
          localparam logic [1:0] ST_CS_HOLD = 2'b10;
        
 000183   logic [1:0]           state;
 000183   logic [1:0]           state_next;
        
 836413   logic [DIV_W-1:0]     div_cnt;
~000084   logic [DIV_W-1:0]     div_q;
 005286   logic [3:0]           half_edge;
 001200   logic [DATA_W-1:0]    tx_shift;
 001181   logic [DATA_W-1:0]    rx_shift;
          /* verilator lint_off UNUSEDSIGNAL */
          // mode_q[1] is the latched CPOL.  It is intentionally not read directly in
          // an expression: spi_sclk uses the registered sclk_q per coding_plan.md 5.4,
          // and the bit is retained as part of the latched MODE field for FP-015.
 000034   logic [1:0]           mode_q;
          /* verilator lint_on UNUSEDSIGNAL */
 000155   logic                 loopback_q;
 005317   logic                 sclk_q;
 001200   logic                 mosi_q;
 000184   logic                 cs_n_q;
        
 000174   logic                 enable_eff;
 000183   logic                 start;
 000211   logic                 continue_run;
 000037   logic [1:0]           mode_eff;
 000034   logic                 cpol_eff;
 000037   logic                 cpha_eff;
 000160   logic                 loopback_eff;
~000087   logic [DIV_W-1:0]     div_eff;
        
 004730   logic                 half_tick;
 000158   logic                 half_tick_h;
 000659   logic                 last_edge;
 005316   logic                 is_sample;
 005315   logic                 is_shift;
 004627   logic                 tx_shift_en;
 001166   logic                 miso_sel;
 001174   logic [DATA_W-1:0]    rx_byte_next;
        
          // ---------------------------------------------------------------------
          // Combinational control and edge decode
          // ---------------------------------------------------------------------
 8433925   always_comb begin
 8433925     state_next     = state;
 8433925     enable_eff     = 1'b0;
 8433925     start          = 1'b0;
 8433925     continue_run   = 1'b0;
 8433925     mode_eff       = 2'b00;
 8433925     cpol_eff       = 1'b0;
 8433925     cpha_eff       = 1'b0;
 8433925     loopback_eff   = 1'b0;
 8433925     div_eff        = {DIV_W{1'b0}};
 8433925     half_tick      = 1'b0;
 8433925     half_tick_h    = 1'b0;
 8433925     last_edge      = 1'b0;
 8433925     is_sample      = 1'b0;
 8433925     is_shift       = 1'b0;
 8433925     tx_shift_en    = 1'b0;
 8433925     miso_sel       = 1'b0;
 8433925     rx_byte_next   = {DATA_W{1'b0}};
 8433925     frame_complete = 1'b0;
 8433925     tx_pop         = 1'b0;
        
            // Same-cycle APB priority at a frame boundary (G2-R1).
 8433925     enable_eff   = apb_ctrl_wr ? apb_ctrl_wdata[0]   : cfg_enable;
 8433925     mode_eff     = apb_ctrl_wr ? apb_ctrl_wdata[2:1] : cfg_mode;
 8433925     cpol_eff     = mode_eff[1];
 8433925     cpha_eff     = mode_eff[0];
 8433925     loopback_eff = apb_ctrl_wr ? apb_ctrl_wdata[3]   : cfg_loopback;
 8433925     div_eff      = apb_div_wr  ? apb_div_wdata        : cfg_div;
        
 8433925     start        = (state == ST_IDLE) && enable_eff && !tx_empty;
 8433925     continue_run = enable_eff && !tx_empty;
        
 8433925     half_tick   = (state == ST_ACTIVE) && (div_cnt == {DIV_W{1'b0}});
 8433925     half_tick_h = (state == ST_CS_HOLD) && (div_cnt == {DIV_W{1'b0}});
 8433925     last_edge   = (half_edge == 4'hF);
        
 8433925     is_sample = (half_edge[0] == mode_q[0]);
 8433925     is_shift  = ~is_sample;
        
 8433925     tx_shift_en = is_shift
                          && !((mode_q[0] == 1'b1) && (half_edge == 4'h0))
 8433925                   && !((mode_q[0] == 1'b0) && (half_edge == 4'hF));
        
 8433925     frame_complete = (state == ST_ACTIVE) && half_tick && last_edge;
 8433925     tx_pop         = start || (frame_complete && continue_run);
        
 8433925     miso_sel     = loopback_q ? mosi_q : spi_miso;
 8433925     rx_byte_next = is_sample ? {rx_shift[DATA_W-2:0], miso_sel} : rx_shift;
        
 8433925     case (state)
 038434       ST_IDLE: begin
 038434         state_next = start ? ST_ACTIVE : ST_IDLE;
              end
 8060902       ST_ACTIVE: begin
 8057557         if (half_tick && last_edge) begin
 003345           state_next = continue_run ? ST_ACTIVE : ST_CS_HOLD;
 8057557         end else begin
 8057557           state_next = ST_ACTIVE;
                end
              end
 334589       ST_CS_HOLD: begin
 334589         state_next = half_tick_h ? ST_IDLE : ST_CS_HOLD;
              end
%000000       default: begin
%000000         state_next = ST_IDLE;
              end
            endcase
          end
        
          // ---------------------------------------------------------------------
          // State register
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 1684420     if (!rst_sync_n) begin
 001400       state <= ST_IDLE;
 1684420     end else begin
 1684420       state <= state_next;
            end
          end
        
          // ---------------------------------------------------------------------
          // Half-period counter
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 001400     if (!rst_sync_n) begin
 001400       div_cnt <= {DIV_W{1'b0}};
 000183     end else if (start) begin
 000183       div_cnt <= div_eff;
 1611935     end else if (state == ST_ACTIVE) begin
 1601367       if (half_tick) begin
 010072         if (last_edge && continue_run) begin
 000496           div_cnt <= div_eff;
 010072         end else begin
 010072           div_cnt <= div_q;
                end
 1601367       end else begin
 1601367         div_cnt <= div_cnt - 16'd1;
              end
 066911     end else if (state == ST_CS_HOLD) begin
 066754       if (half_tick_h) begin
 000157         div_cnt <= {DIV_W{1'b0}};
 066754       end else begin
 066754         div_cnt <= div_cnt - 16'd1;
              end
 005391     end else begin
 005391       div_cnt <= {DIV_W{1'b0}};
            end
          end
        
          // ---------------------------------------------------------------------
          // Half-edge counter
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 001400     if (!rst_sync_n) begin
 001400       half_edge <= 4'h0;
 000183     end else if (start) begin
 000183       half_edge <= 4'h0;
 1611935     end else if (state == ST_ACTIVE) begin
 1601367       if (half_tick) begin
 010568         half_edge <= half_edge + 4'd1;
              end
 072302     end else begin
 072302       half_edge <= 4'h0;
            end
          end
        
          // ---------------------------------------------------------------------
          // TX shift register
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 001400     if (!rst_sync_n) begin
 001400       tx_shift <= {DATA_W{1'b0}};
 000183     end else if (start) begin
 000183       tx_shift <= tx_rdata;
 1611935     end else if (state == ST_ACTIVE) begin
 000496       if (half_tick && last_edge && continue_run) begin
 000496         tx_shift <= tx_rdata;
 1606816       end else if (half_tick && tx_shift_en) begin
 004623         tx_shift <= {tx_shift[DATA_W-2:0], 1'b0};
              end
            end
          end
        
          // ---------------------------------------------------------------------
          // MOSI output register
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 001400     if (!rst_sync_n) begin
 001400       mosi_q <= 1'b0;
 000679     end else if (start || (state == ST_ACTIVE && half_tick && last_edge && continue_run)) begin
 000581       if (!cpha_eff) begin
 000581         mosi_q <= tx_rdata[DATA_W-1];
              end
 000097     end else if (state == ST_ACTIVE && half_tick &&
 000097                  (mode_q[0] == 1'b1) && (half_edge == 4'h0)) begin
 000097       mosi_q <= tx_shift[DATA_W-1];
 004623     end else if (state == ST_ACTIVE && half_tick && tx_shift_en) begin
 004623       mosi_q <= tx_shift[DATA_W-2];
 1678864     end else if (state == ST_CS_HOLD && half_tick_h) begin
 000157       mosi_q <= 1'b0;
            end
          end
        
          // ---------------------------------------------------------------------
          // RX shift register
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 001400     if (!rst_sync_n) begin
 001400       rx_shift <= {DATA_W{1'b0}};
 000183     end else if (start) begin
 000183       rx_shift <= {DATA_W{1'b0}};
 000496     end else if (state == ST_ACTIVE && half_tick && last_edge && continue_run) begin
 000496       rx_shift <= {DATA_W{1'b0}};
 1678519     end else if (state == ST_ACTIVE && half_tick && is_sample) begin
 005222       rx_shift <= {rx_shift[DATA_W-2:0], miso_sel};
            end
          end
        
          // ---------------------------------------------------------------------
          // Latched frame configuration
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 001400     if (!rst_sync_n) begin
 001400       mode_q     <= 2'b00;
 001400       div_q      <= {DIV_W{1'b0}};
 001400       loopback_q <= 1'b0;
 1683741     end else if (start || (state == ST_ACTIVE && half_tick && last_edge && continue_run)) begin
 000679       mode_q     <= mode_eff;
 000679       div_q      <= div_eff;
 000679       loopback_q <= loopback_eff;
            end
          end
        
          // ---------------------------------------------------------------------
          // SCLK register
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 001400     if (!rst_sync_n) begin
 001400       sclk_q <= 1'b0;
 000183     end else if (start) begin
 000183       sclk_q <= cpol_eff;
 000496     end else if (state == ST_ACTIVE && half_tick && last_edge && continue_run) begin
 000496       sclk_q <= cpol_eff;
 1673669     end else if (state == ST_ACTIVE && half_tick) begin
 010072       sclk_q <= ~sclk_q;
            end
          end
        
          // ---------------------------------------------------------------------
          // Registered CS output (Moore decode of the next state)
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 1684420     if (!rst_sync_n) begin
 001400       cs_n_q <= 1'b1;
 1684420     end else begin
 1684420       cs_n_q <= (state_next == ST_IDLE);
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
        
