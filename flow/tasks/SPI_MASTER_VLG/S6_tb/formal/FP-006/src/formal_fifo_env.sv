// Thin structural environment around the probe-instrumented spi_fifo.
module formal_fifo_env (
  input  logic        PCLK,
  input  logic        rst_sync_n,
  input  logic        push,
  input  logic [7:0]  push_data,
  input  logic        pop,

  output logic [7:0]  rdata,
  output logic        full,
  output logic        empty,
  output logic [4:0]  level,
  output logic [4:0]  level_next,
  output logic        push_ok,
  output logic        pop_ok,
  output logic [3:0]  wr_ptr,
  output logic [3:0]  rd_ptr
);

  spi_fifo u_dut (
    .PCLK       (PCLK),
    .rst_sync_n (rst_sync_n),
    .push       (push),
    .push_data  (push_data),
    .pop        (pop),
    .rdata      (rdata),
    .full       (full),
    .empty      (empty),
    .level      (level),
    .level_next (level_next),
    .push_ok    (push_ok),
    .pop_ok     (pop_ok),
    .wr_ptr_o   (wr_ptr),
    .rd_ptr_o   (rd_ptr)
  );

endmodule
