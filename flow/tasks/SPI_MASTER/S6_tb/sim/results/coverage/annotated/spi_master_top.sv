//      // verilator_coverage annotation
        // SPI master top level: APB3 register interface, TX/RX FIFOs, frame engine, and
        // reset synchronizer.
        //
        // The port list is frozen by the G1 interface (spec.md Table 2.1).  There are
        // no test, debug, or scan ports.  The top level contains no sequential logic
        // other than the reset synchronizer; the module outputs are direct connections
        // to the top-level ports.
        module spi_master_top (
 1685617   input  logic         PCLK,
 000204   input  logic         PRESETn,
        
~000461   input  logic [11:0]  PADDR,
 000424   input  logic         PSEL,
 002475   input  logic         PENABLE,
 000421   input  logic         PWRITE,
 000588   input  logic [31:0]  PWDATA,
~000526   output logic [31:0]  PRDATA,
%000001   output logic         PREADY,
%000000   output logic         PSLVERR,
        
 005320   output logic         spi_sclk,
 000184   output logic         spi_cs_n,
 001200   output logic         spi_mosi,
 000297   input  logic         spi_miso,
 000012   output logic         spi_irq
        );
        
 000204   logic rst_sync_n;
        
          // APB read/response nets.
~000526   logic [31:0] prdata_int;
%000001   logic        pready_int;
%000000   logic        pslverr_int;
        
          // SPI pin nets.
 005320   logic spi_sclk_int;
 000184   logic spi_cs_n_int;
 001200   logic spi_mosi_int;
 000012   logic spi_irq_int;
        
          // TX FIFO interface.
 000792   logic        tx_push;
 000588   logic [7:0]  tx_push_data;
 000680   logic        tx_pop;
 000342   logic [7:0]  tx_rdata;
 000026   logic        tx_full;
 000218   logic        tx_empty;
 000735   logic [4:0]  tx_level;
 001380   logic [4:0]  tx_level_next;
 000787   logic        tx_push_ok;
 000680   logic        tx_pop_ok;
        
          // RX FIFO interface.
 000658   logic        rx_push;
 001174   logic [7:0]  rx_push_data;
 000355   logic        rx_pop;
 000205   logic [7:0]  rx_rdata;
 000026   logic        rx_full;
 000174   logic        rx_empty;
 000517   logic [4:0]  rx_level;
 000765   logic [4:0]  rx_level_next;
 000649   logic        rx_push_ok;
        
          // Register/engine configuration interface.
 000174   logic        cfg_enable;
 000037   logic [1:0]  cfg_mode;
 000160   logic        cfg_loopback;
~000087   logic [15:0] cfg_div;
 000374   logic        apb_ctrl_wr;
 000588   logic [3:0]  apb_ctrl_wdata;
 000165   logic        apb_div_wr;
 000588   logic [15:0] apb_div_wdata;
        
          // Engine status.
 000183   logic        busy;
 000658   logic        frame_complete;
        
          assign PRDATA   = prdata_int;
          assign PREADY   = pready_int;
          assign PSLVERR  = pslverr_int;
          assign spi_sclk = spi_sclk_int;
          assign spi_cs_n = spi_cs_n_int;
          assign spi_mosi = spi_mosi_int;
          assign spi_irq  = spi_irq_int;
        
          spi_reset_sync #(
            .STAGES(2)
          ) u_reset_sync (
            .PCLK      (PCLK),
            .PRESETn   (PRESETn),
            .rst_sync_n(rst_sync_n)
          );
        
          spi_fifo #(
            .DW(8),
            .DEPTH(16),
            .PTR_W(4),
            .LEVEL_W(5)
          ) u_tx_fifo (
            .PCLK      (PCLK),
            .rst_sync_n(rst_sync_n),
            .push      (tx_push),
            .push_data (tx_push_data),
            .pop       (tx_pop),
            .rdata     (tx_rdata),
            .full      (tx_full),
            .empty     (tx_empty),
            .level     (tx_level),
            .level_next(tx_level_next),
            .push_ok   (tx_push_ok),
            .pop_ok    (tx_pop_ok)
          );
        
          /* verilator lint_off PINCONNECTEMPTY */
          // RX FIFO pop_ok is intentionally not used at the top: the APB read mux
          // uses rx_empty, and spi_fifo qualifies the pop internally (coding_plan
          // 5.5; the RX pop qualification is not an APB register input).
          spi_fifo #(
            .DW(8),
            .DEPTH(16),
            .PTR_W(4),
            .LEVEL_W(5)
          ) u_rx_fifo (
            .PCLK      (PCLK),
            .rst_sync_n(rst_sync_n),
            .push      (rx_push),
            .push_data (rx_push_data),
            .pop       (rx_pop),
            .rdata     (rx_rdata),
            .full      (rx_full),
            .empty     (rx_empty),
            .level     (rx_level),
            .level_next(rx_level_next),
            .push_ok   (rx_push_ok),
            .pop_ok    ()
          );
          /* verilator lint_on PINCONNECTEMPTY */
        
          spi_apb_regs #(
            .ADDR_W(12),
            .DATA_W(32),
            .LEVEL_W(5)
          ) u_apb_regs (
            .PCLK           (PCLK),
            .rst_sync_n     (rst_sync_n),
            .PADDR          (PADDR),
            .PSEL           (PSEL),
            .PENABLE        (PENABLE),
            .PWRITE         (PWRITE),
            .PWDATA         (PWDATA),
            .PRDATA         (prdata_int),
            .PREADY         (pready_int),
            .PSLVERR        (pslverr_int),
            .tx_level       (tx_level),
            .tx_full        (tx_full),
            .tx_empty       (tx_empty),
            .tx_push_ok     (tx_push_ok),
            .tx_pop_ok      (tx_pop_ok),
            .tx_level_next  (tx_level_next),
            .rx_level       (rx_level),
            .rx_full        (rx_full),
            .rx_empty       (rx_empty),
            .rx_push_ok     (rx_push_ok),
            .rx_level_next  (rx_level_next),
            .rx_rdata       (rx_rdata),
            .frame_complete (frame_complete),
            .busy           (busy),
            .cfg_enable     (cfg_enable),
            .cfg_mode       (cfg_mode),
            .cfg_loopback   (cfg_loopback),
            .cfg_div        (cfg_div),
            .apb_ctrl_wr    (apb_ctrl_wr),
            .apb_ctrl_wdata (apb_ctrl_wdata),
            .apb_div_wr     (apb_div_wr),
            .apb_div_wdata  (apb_div_wdata),
            .tx_push        (tx_push),
            .tx_push_data   (tx_push_data),
            .rx_pop         (rx_pop),
            .spi_irq        (spi_irq_int)
          );
        
          spi_engine #(
            .DIV_W(16),
            .DATA_W(8)
          ) u_engine (
            .PCLK          (PCLK),
            .rst_sync_n    (rst_sync_n),
            .cfg_enable    (cfg_enable),
            .cfg_mode      (cfg_mode),
            .cfg_loopback  (cfg_loopback),
            .cfg_div       (cfg_div),
            .apb_ctrl_wr   (apb_ctrl_wr),
            .apb_ctrl_wdata(apb_ctrl_wdata),
            .apb_div_wr    (apb_div_wr),
            .apb_div_wdata (apb_div_wdata),
            .tx_rdata      (tx_rdata),
            .tx_empty      (tx_empty),
            .spi_miso      (spi_miso),
            .spi_sclk      (spi_sclk_int),
            .spi_cs_n      (spi_cs_n_int),
            .spi_mosi      (spi_mosi_int),
            .busy          (busy),
            .tx_pop        (tx_pop),
            .frame_complete(frame_complete),
            .rx_push_data  (rx_push_data)
          );
        
          assign rx_push = frame_complete;
        
        endmodule
        
