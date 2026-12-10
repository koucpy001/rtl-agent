//      // verilator_coverage annotation
        // APB3 register file, address decode, read mux, side-effect strobes, and
        // interrupt/threshold block for the SPI master.
        //
        // Zero wait states: PREADY is tied high and PSLVERR is tied low.  Every side
        // effect is a one-cycle strobe at the rising PCLK edge that ends the APB3
        // access phase (PSEL=1, PENABLE=1, PREADY=1).  Reads are combinational.
        //
        // The read mux is split: the 16:1 RX FIFO mux is selected directly onto
        // PRDATA, in parallel with the small register-file mux (microarch.md 5.3).
        module spi_apb_regs #(
          parameter int ADDR_W  = 12,
          parameter int DATA_W  = 32,
          parameter int LEVEL_W = 5
        ) (
 1685617   input  logic                  PCLK,
 000204   input  logic                  rst_sync_n,
        
~000461   input  logic [ADDR_W-1:0]     PADDR,
 000424   input  logic                  PSEL,
 002475   input  logic                  PENABLE,
 000421   input  logic                  PWRITE,
          /* verilator lint_off UNUSEDSIGNAL */
          // Bits [31:16] are reserved APB write-data bits and are ignored by the
          // register map (F-007); they are part of the frozen 32-bit APB interface.
 000588   input  logic [DATA_W-1:0]     PWDATA,
          /* verilator lint_on UNUSEDSIGNAL */
~000526   output logic [DATA_W-1:0]     PRDATA,
%000001   output logic                  PREADY,
%000000   output logic                  PSLVERR,
        
 000735   input  logic [LEVEL_W-1:0]    tx_level,
 000026   input  logic                  tx_full,
 000218   input  logic                  tx_empty,
 000787   input  logic                  tx_push_ok,
 000680   input  logic                  tx_pop_ok,
 001380   input  logic [LEVEL_W-1:0]    tx_level_next,
        
 000517   input  logic [LEVEL_W-1:0]    rx_level,
 000026   input  logic                  rx_full,
 000174   input  logic                  rx_empty,
 000649   input  logic                  rx_push_ok,
 000765   input  logic [LEVEL_W-1:0]    rx_level_next,
 000205   input  logic [7:0]            rx_rdata,
        
 000658   input  logic                  frame_complete,
 000183   input  logic                  busy,
        
 000174   output logic                  cfg_enable,
 000037   output logic [1:0]            cfg_mode,
 000160   output logic                  cfg_loopback,
~000087   output logic [15:0]           cfg_div,
 000374   output logic                  apb_ctrl_wr,
 000588   output logic [3:0]            apb_ctrl_wdata,
 000165   output logic                  apb_div_wr,
 000588   output logic [15:0]           apb_div_wdata,
        
 000792   output logic                  tx_push,
 000588   output logic [7:0]            tx_push_data,
 000355   output logic                  rx_pop,
        
 000012   output logic                  spi_irq
        );
        
          localparam logic [9:0] WORD_CTRL       = 10'd0;
          localparam logic [9:0] WORD_CLK_DIV    = 10'd1;
          localparam logic [9:0] WORD_STATUS     = 10'd2;
          localparam logic [9:0] WORD_INT_EN     = 10'd3;
          localparam logic [9:0] WORD_INT_STATUS = 10'd4;
          localparam logic [9:0] WORD_TX_DATA    = 10'd5;
          localparam logic [9:0] WORD_RX_DATA    = 10'd6;
          localparam logic [9:0] WORD_TX_THRESH  = 10'd7;
          localparam logic [9:0] WORD_RX_THRESH  = 10'd8;
          localparam logic [9:0] LAST_REG        = 10'd8;
        
~000461   logic [9:0]  word_addr;
 000027   logic        addr_aligned;
 000042   logic        addr_hit;
 002475   logic        apb_access;
 001506   logic        apb_write;
 000879   logic        apb_read;
        
 000374   logic        wr_ctrl;
 000165   logic        wr_clk_div;
 000062   logic        wr_int_en;
 000046   logic        wr_int_status;
 000792   logic        wr_tx_data;
 000025   logic        wr_tx_thresh;
 000020   logic        wr_rx_thresh;
 000355   logic        rd_rx_data;
        
~000028   logic [4:0]  w1c_mask;
 000658   logic [4:0]  set_mask;
~000178   logic [4:0]  int_status_next;
~000016   logic [4:0]  tx_thresh_eff;
%000009   logic [4:0]  rx_thresh_eff;
 000203   logic        tx_cond_pre;
 000210   logic        tx_cond_next;
 000189   logic        tx_thresh_set;
 000164   logic        rx_cond_pre;
 000200   logic        rx_cond_next;
 000163   logic        rx_thresh_set;
 000032   logic        tx_ovf_set;
 000010   logic        rx_ovf_set;
 000658   logic        tx_done_set;
        
 000332   logic        sel_rx;
 000636   logic        sel_reg;
~000559   logic [DATA_W-1:0] regfile_rdata;
        
~000019   logic [4:0]  int_en_q;
~000175   logic [4:0]  int_status_q;
~000016   logic [4:0]  tx_thresh_q;
%000009   logic [4:0]  rx_thresh_q;
 000203   logic        tx_low_prev_q;
 000164   logic        rx_high_prev_q;
        
          // ---------------------------------------------------------------------
          // APB3 decode
          // ---------------------------------------------------------------------
          assign PREADY      = 1'b1;
          assign PSLVERR     = 1'b0;
          assign word_addr   = PADDR[11:2];
          assign addr_aligned = (PADDR[1:0] == 2'b00);
          assign addr_hit    = addr_aligned && (word_addr <= LAST_REG);
          assign apb_access  = PSEL && PENABLE && PREADY;
          assign apb_write   = apb_access && PWRITE  && addr_hit;
          assign apb_read    = apb_access && !PWRITE && addr_hit;
        
          assign wr_ctrl       = apb_write && (word_addr == WORD_CTRL);
          assign wr_clk_div    = apb_write && (word_addr == WORD_CLK_DIV);
          assign wr_int_en     = apb_write && (word_addr == WORD_INT_EN);
          assign wr_int_status = apb_write && (word_addr == WORD_INT_STATUS);
          assign wr_tx_data    = apb_write && (word_addr == WORD_TX_DATA);
          assign wr_tx_thresh  = apb_write && (word_addr == WORD_TX_THRESH);
          assign wr_rx_thresh  = apb_write && (word_addr == WORD_RX_THRESH);
          assign rd_rx_data    = apb_read  && (word_addr == WORD_RX_DATA);
        
          // Same-cycle values for the engine's frame-boundary decision (G2-R1).
          assign apb_ctrl_wr    = wr_ctrl;
          assign apb_ctrl_wdata = PWDATA[3:0];
          assign apb_div_wr     = wr_clk_div;
          assign apb_div_wdata  = PWDATA[15:0];
        
          // FIFO side-effect ports.
          assign tx_push      = wr_tx_data;
          assign tx_push_data = PWDATA[7:0];
          assign rx_pop       = rd_rx_data;
        
          // ---------------------------------------------------------------------
          // Threshold history and event set strobes
          // ---------------------------------------------------------------------
          assign tx_thresh_eff = wr_tx_thresh ? PWDATA[4:0] : tx_thresh_q;
          assign tx_cond_pre   = wr_tx_thresh ? (tx_level <= PWDATA[4:0]) : tx_low_prev_q;
          assign tx_cond_next  = (tx_level_next <= tx_thresh_eff);
          assign tx_thresh_set = tx_pop_ok && tx_cond_next && !tx_cond_pre;
        
          assign rx_thresh_eff = wr_rx_thresh ? PWDATA[4:0] : rx_thresh_q;
          assign rx_cond_pre   = wr_rx_thresh ? (rx_level >= PWDATA[4:0]) : rx_high_prev_q;
          assign rx_cond_next  = (rx_level_next >= rx_thresh_eff);
          assign rx_thresh_set = rx_push_ok && rx_cond_next && !rx_cond_pre;
        
          assign tx_ovf_set  = rst_sync_n && tx_push && !tx_push_ok;
          assign rx_ovf_set  = frame_complete && !rx_push_ok;
          assign tx_done_set = frame_complete;
        
          assign w1c_mask       = wr_int_status ? PWDATA[4:0] : 5'h0;
          assign set_mask       = {rx_ovf_set, tx_ovf_set, tx_done_set,
                                   rx_thresh_set, tx_thresh_set};
          assign int_status_next = (int_status_q & ~w1c_mask) | set_mask;
        
          assign spi_irq        = |(int_status_q & int_en_q);
        
          // ---------------------------------------------------------------------
          // Read data
          // ---------------------------------------------------------------------
          assign sel_rx  = rst_sync_n && apb_read && (word_addr == WORD_RX_DATA) && !rx_empty;
          assign sel_reg = rst_sync_n && apb_read &&
                           ((word_addr != WORD_RX_DATA) || rx_empty);
        
 8433925   always_comb begin
 8433925     regfile_rdata = {DATA_W{1'b0}};
 8433925     case (word_addr)
 7590629       WORD_CTRL: begin
 7590629         regfile_rdata = {28'h0, cfg_loopback, cfg_mode, cfg_enable};
              end
 003019       WORD_CLK_DIV: begin
 003019         regfile_rdata = {16'h0000, cfg_div};
              end
 006519       WORD_STATUS: begin
 006519         regfile_rdata = {17'h0, rx_level, tx_level,
 006519                          rx_empty, rx_full, tx_empty, tx_full, busy};
              end
 003770       WORD_INT_EN: begin
 003770         regfile_rdata = {27'h0, int_en_q};
              end
 005523       WORD_INT_STATUS: begin
 005523         regfile_rdata = {27'h0, int_status_q};
              end
 815714       WORD_TX_DATA: begin
 815714         regfile_rdata = {DATA_W{1'b0}};
              end
 004423       WORD_RX_DATA: begin
 004423         regfile_rdata = {DATA_W{1'b0}};
              end
 000759       WORD_TX_THRESH: begin
 000759         regfile_rdata = {27'h0, tx_thresh_q};
              end
 002981       WORD_RX_THRESH: begin
 002981         regfile_rdata = {27'h0, rx_thresh_q};
              end
 000588       default: begin
 000588         regfile_rdata = {DATA_W{1'b0}};
              end
            endcase
          end
        
 8434103   always_comb begin
 8434103     PRDATA = {DATA_W{1'b0}};
 001725     if (sel_rx) begin
 001725       PRDATA = {{(DATA_W-8){1'b0}}, rx_rdata};
 8428829     end else if (sel_reg) begin
 003549       PRDATA = regfile_rdata;
            end
          end
        
          // ---------------------------------------------------------------------
          // Register file, interrupt flags, and threshold history
          // ---------------------------------------------------------------------
 1685820   always_ff @(posedge PCLK or negedge rst_sync_n) begin
 1684420     if (!rst_sync_n) begin
 001400       cfg_enable    <= 1'b0;
 001400       cfg_mode      <= 2'b00;
 001400       cfg_loopback  <= 1'b0;
 001400       cfg_div       <= 16'h0000;
 001400       int_en_q      <= 5'h00;
 001400       int_status_q  <= 5'h00;
 001400       tx_thresh_q   <= 5'h00;
 001400       rx_thresh_q   <= 5'h01;
 001400       tx_low_prev_q <= 1'b1;
 001400       rx_high_prev_q <= 1'b0;
 1684420     end else begin
 1684046       if (wr_ctrl) begin
 000374         cfg_enable   <= PWDATA[0];
 000374         cfg_mode     <= PWDATA[2:1];
 000374         cfg_loopback <= PWDATA[3];
              end
 1684255       if (wr_clk_div) begin
 000165         cfg_div <= PWDATA[15:0];
              end
 1684358       if (wr_int_en) begin
 000062         int_en_q <= PWDATA[4:0];
              end
 1684395       if (wr_tx_thresh) begin
 000025         tx_thresh_q <= PWDATA[4:0];
              end
 1684400       if (wr_rx_thresh) begin
 000020         rx_thresh_q <= PWDATA[4:0];
              end
 1684420       int_status_q   <= int_status_next;
 1684420       tx_low_prev_q  <= tx_cond_next;
 1684420       rx_high_prev_q <= rx_cond_next;
            end
          end
        
        endmodule
        
