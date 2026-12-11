# 编码计划：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S3_microarch` |
| Gate | `G2` |
| Owner | `microarchitect` |
| Status | Ready for G2 review |
| Basis | `microarch.md`、`fsm.md`、`timing.md`、`../S1_spec/spec.md`（F-001…F-057）、`../S2_arch/architecture.md` §8 |
| Companion artifacts | `microarch.md`、`fsm.md`、`timing.md`、`grill.md` |

本文档给 S5 的 RTL designer 提供文件顺序、模块/参数/端口、流水线寄存器、编码规则、
lint/综合检查、验证钩子和所有权边界。S3 不写 RTL；S5 按本文档实现，不得重新决定
架构或流水级数。

---

## 1. 文件顺序与模块映射

### 1.1 编译/读取顺序

叶子模块先，顶层最后：

```text
1. rtl/core/sync2_ff.sv          // sync2_ff #(WIDTH)
2. rtl/core/reset_sync.sv        // reset_sync
3. rtl/core/axi_lite_slave.sv    // axi_lite_slave #(ADDR_W, DATA_W, STRB_W)
4. rtl/core/reg_block.sv         // reg_block #(ADDR_W, DATA_W, STRB_W)
5. rtl/core/axi_lite_regfile.sv  // top, wiring only
```

- 每个文件一个 module，文件名与 module 名一致。
- 顶层不包含功能 `always_ff`/`always_comb`；只允许实例化、端口连线、lint sink。
- `sync2_ff` 和 `reset_sync` 不依赖其他模块；`axi_lite_slave`/`reg_block` 不
  互相实例化；只有 top 实例化它们。

### 1.2 模块映射

| 模块 | 文件 | 职责 | 依赖 | Owner |
|---|---|---|---|---|
| `sync2_ff` | `rtl/core/sync2_ff.sv` | 2FF 数据同步器 | 无 | rtl-designer |
| `reset_sync` | `rtl/core/reset_sync.sv` | 2FF 复位同步器 | 无 | rtl-designer |
| `axi_lite_slave` | `rtl/core/axi_lite_slave.sv` | AXI4-Lite 五通道、AW/W 捕获、2-stage B/R、busy、同周期写请求 | 无（只用内部寄存器） | rtl-designer |
| `reg_block` | `rtl/core/reg_block.sv` | 解码、寄存器、读 mux、W1C、IRQ、`irq_o` | 无（只用内部寄存器） | rtl-designer |
| `axi_lite_regfile` | `rtl/core/axi_lite_regfile.sv` | 端口、实例、连线、lint sink | 上述四个 | rtl-designer |

---

## 2. 参数与端口

### 2.1 `sync2_ff`

```systemverilog
module sync2_ff #(
  parameter int WIDTH = 1
) (
  input  logic             clk_i,
  input  logic             rst_ni,
  input  logic [WIDTH-1:0] d_i,
  output logic [WIDTH-1:0] q_o
);
```

实现要求：

- `(* ASYNC_REG = "TRUE" *) logic [WIDTH-1:0] ff1_q, ff2_q;`
- `always_ff @(posedge clk_i or negedge rst_ni)`：复位时两级清 0；否则
  `ff1_q <= d_i; ff2_q <= ff1_q;`。
- `assign q_o = ff2_q;`
- 两级之间、`d_i` 到 `ff1_q`、`ff2_q` 到 `q_o` 不得插入组合逻辑。
- 不做边沿检测、arming、复位同步。

### 2.2 `reset_sync`

```systemverilog
module reset_sync (
  input  logic clk_i,
  input  logic arst_ni,
  output logic rst_ni
);
```

实现要求：

- `(* ASYNC_REG = "TRUE" *) logic q1_q, q2_q;`
- `always_ff @(posedge clk_i or negedge arst_ni)`：复位时 `{q1_q,q2_q} <= 2'b00`；
  否则 `q1_q <= 1'b1; q2_q <= q1_q;`。
- `assign rst_ni = q2_q;`
- 两级之间不得插入组合逻辑；`rst_ni` 只由 `q2_q` 驱动。
- 不复用 `sync2_ff`；不产生其他复位。

### 2.3 `axi_lite_slave`

```systemverilog
module axi_lite_slave #(
  parameter int ADDR_W = 12,
  parameter int DATA_W = 32,
  parameter int STRB_W = 4
) (
  input  logic                 aclk,
  input  logic                 rst_ni,
  input  logic [ADDR_W-1:0]    awaddr,
  input  logic [2:0]           awprot,
  input  logic                 awvalid,
  output logic                 awready,
  input  logic [DATA_W-1:0]    wdata,
  input  logic [STRB_W-1:0]    wstrb,
  input  logic                 wvalid,
  output logic                 wready,
  output logic [1:0]           bresp,
  output logic                 bvalid,
  input  logic                 bready,
  input  logic [ADDR_W-1:0]    araddr,
  input  logic [2:0]           arprot,
  input  logic                 arvalid,
  output logic                 arready,
  output logic [DATA_W-1:0]    rdata,
  output logic [1:0]           rresp,
  output logic                 rvalid,
  input  logic                 rready,
  output logic                 wr_valid,
  output logic [ADDR_W-1:0]    wr_addr,
  output logic [DATA_W-1:0]    wr_data,
  output logic [STRB_W-1:0]    wr_strb,
  input  logic                 wr_ready,
  input  logic [1:0]           wr_resp,
  output logic                 rd_valid,
  output logic [ADDR_W-1:0]    rd_addr,
  input  logic                 rd_ready,
  input  logic [DATA_W-1:0]    rd_data,
  input  logic [1:0]           rd_resp
);
```

内部状态（全部异步复位到 0）：

```systemverilog
// write capture / pipeline
logic                 aw_pending_q, w_pending_q;
logic                 wr_busy_q;
logic [ADDR_W-1:0]    awaddr_q;
logic [DATA_W-1:0]    wdata_q;
logic [STRB_W-1:0]    wstrb_q;
logic [1:0]           bresp_d1_q;
logic                 bvalid_d1_q;
logic [1:0]           bresp_q;
logic                 bvalid_q;

// read pipeline
logic                 rd_busy_q;
logic [ADDR_W-1:0]    araddr_q;
logic                 rvalid_s1_q;
logic [DATA_W-1:0]    rdata_q;
logic [1:0]           rresp_q;
logic                 rvalid_q;

// T+1 stage-1 combinational samples (not flops)
logic [DATA_W-1:0]    rdata_s1;
logic [1:0]           rresp_s1;

// rd_ready is a constant contract input (rst_ni); consume it for lint
logic                 unused_rd_ready;
```

顶层输出/接口（**禁止 alias**）：

```systemverilog
assign bvalid  = bvalid_q;
assign bresp   = bresp_q;
assign rvalid  = rvalid_q;
assign rdata   = rdata_q;
assign rresp   = rresp_q;

assign rd_valid = rvalid_s1_q;
assign rd_addr  = araddr_q;

assign rdata_s1 = rd_data;
assign rresp_s1 = rd_resp;

assign unused_rd_ready = rd_ready;   // constant rst_ni; lint sink only
```

- `bvalid_d1_q`/`rvalid_s1_q` 是内部 stage-1，**不得**直接接到 `bvalid`/`rvalid`。
- `rd_valid` 是 `rvalid_s1_q`，只在 T+1 为 1；`rvalid` 只在 T+2 为 1。
- `bvalid`/`bresp`/`rvalid`/`rdata`/`rresp` 不得组合依赖 `bready`/`rready`。

组合方程见 `microarch.md` §5.6 和 `fsm.md` §2–§5：

```text
awready = rst_ni & ~aw_pending_q & ~wr_busy_q
wready  = rst_ni & ~w_pending_q  & ~wr_busy_q
arready = rst_ni & ~rd_busy_q

aw_hs = awvalid & awready
w_hs  = wvalid  & wready
ar_hs = arvalid & arready
b_hs  = bvalid_q & bready
r_hs  = rvalid_q & rready

aw_present = aw_pending_q | aw_hs
w_present  = w_pending_q  | w_hs
wr_valid   = rst_ni & aw_present & w_present & ~wr_busy_q & wr_ready
wr_addr    = aw_pending_q ? awaddr_q : awaddr
wr_data    = w_pending_q  ? wdata_q  : wdata
wr_strb    = w_pending_q  ? wstrb_q  : wstrb
```

**READY pending 选择：** 任务摘要用 `~aw_pending & ~w_pending` 简写；实现按每通道
解释：`awready` 只看 `aw_pending_q`，`wready` 只看 `w_pending_q`。如果两者都抑制
两个 pending，AW-first/W-first 会锁死，违反 `F-016`；S2 §8.7 的逐通道方程是权威。

时序实现骨架：

```systemverilog
always_ff @(posedge aclk or negedge rst_ni) begin
  if (!rst_ni) begin
    aw_pending_q <= 1'b0;
    w_pending_q  <= 1'b0;
    wr_busy_q    <= 1'b0;
    awaddr_q     <= '0;
    wdata_q      <= '0;
    wstrb_q      <= '0;
    bresp_d1_q   <= 2'b00;
    bvalid_d1_q  <= 1'b0;
    bresp_q      <= 2'b00;
    bvalid_q     <= 1'b0;
    rd_busy_q    <= 1'b0;
    araddr_q     <= '0;
    rvalid_s1_q  <= 1'b0;
    rdata_q      <= '0;
    rresp_q      <= 2'b00;
    rvalid_q     <= 1'b0;
  end else begin
    // T: pending capture/consume
    aw_pending_q <= (aw_pending_q | aw_hs) & ~wr_valid;
    w_pending_q  <= (w_pending_q  | w_hs)  & ~wr_valid;
    if (aw_hs & ~wr_valid) awaddr_q <= awaddr;
    if (w_hs  & ~wr_valid) begin
      wdata_q <= wdata;
      wstrb_q <= wstrb;
    end

    // T: write stage-1 + busy
    if (wr_valid) bresp_d1_q <= wr_resp;
    bvalid_d1_q <= wr_valid;                    // one-cycle pulse
    wr_busy_q   <= wr_valid | (wr_busy_q & ~b_hs);

    // T: read address capture + pulse + busy
    if (ar_hs) araddr_q <= araddr;
    rvalid_s1_q <= ar_hs;                       // one-cycle pulse
    rd_busy_q   <= ar_hs | (rd_busy_q & ~r_hs);

    // T+1: explicit output stage (NO alias)
    if (bvalid_d1_q) begin
      bresp_q  <= bresp_d1_q;
      bvalid_q <= bvalid_d1_q;
    end else if (b_hs) begin
      bvalid_q <= 1'b0;
    end

    if (rvalid_s1_q) begin
      rdata_q  <= rdata_s1;
      rresp_q  <= rresp_s1;
      rvalid_q <= rvalid_s1_q;
    end else if (r_hs) begin
      rvalid_q <= 1'b0;
    end
  end
end
```

实现时必须保持：

- `bvalid_d1_q`/`rvalid_s1_q` **每时钟赋值**，只在 T+1 为 1；不得保持、不得 alias。
- `rd_ready` 恒为 `rst_ni`，只做 lint sink；不得用它 gate `rvalid_s1_q`/`rd_valid`。
- `bvalid_q`/`rvalid_q` 只在 T+1 沿装载；T+1 周期顶层 BVALID/RVALID 仍为 0。
- `wr_busy_q`/`rd_busy_q` 从 T 覆盖到 B/R 握手；T+1/T+2 READY=0，T+3 才可再接受。
- `aw_pending_q`/`w_pending_q` 的捕获优先级：`wr_valid` 消费优先于捕获。
- `bvalid`/`bresp`/`rvalid`/`rdata`/`rresp` 是 output-stage 寄存器，不组合依赖
  `bready`/`rready`。
- `awprot`/`arprot` 只进 lint sink，不参与功能。

### 2.4 `reg_block`

```systemverilog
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
```

内部状态（全部异步复位到 0）：

```systemverilog
logic [DATA_W-1:0] scratch_q, scratch2_q;
logic              ctrl_enable_q;
logic [3:0]        irq_enable_q;
logic [3:0]        irq_status_q;
logic [3:0]        ff2_q;       // irq_sync_i previous sample (irq_sync_q)
logic [3:0]        armed_q;
logic [1:0]        arm_count_q;
```

实现要求：

- `wr_ready = rst_ni; rd_ready = rst_ni;` 恒为内部复位；无等待状态。
- 写、读各一份独立解码；不要用同一个 `word` 同时服务读写。
- `wr_resp` 只依赖 `wr_addr` 解码；不要依赖 `wr_valid`/`wr_data`/`wr_strb`。
- `rd_data`/`rd_resp` 只依赖 `rd_addr` 和当前寄存器状态；不要依赖
  `wr_valid`/`wr_data`/`wr_strb`/`rd_valid`。`rd_addr` 是 T 捕获的 `araddr_q`；
  T+1 的 `rdata_s1`/`rresp_s1` 直接取 `rd_data`/`rd_resp`。
- `rd_valid` 只做 lint sink；不得进入读 mux。
- W1C set-priority：`irq_clear = (wr_ok && wr_word==4 && wr_strb[0]) ? wr_data[3:0] : 4'd0`；
  `irq_status_q <= (irq_status_q & ~irq_clear) | irq_rising`；同 bit set=1、clear=1
  时 next=1。不得使用 clear-priority 顺序（先 OR set 再 AND ~clear），它会得到
  clear-wins，违反 `F-039`。`irq_rising = irq_sync_i & ~ff2_q & armed_q`。
- arming：`arm_count_q` 2 位饱和计数器；前两个沿只递增；第三个沿起
  `armed_q <= armed_q | ~irq_sync_i`；`ff2_q <= irq_sync_i` 每沿更新。
- `irq_o = rst_ni && |(irq_status_q & irq_enable_q)`。
- 所有 `unique case` 必须有 `default`，避免 latch 和 CASEINCOMPLETE。

### 2.5 `axi_lite_regfile`（top）

```systemverilog
module axi_lite_regfile #(
  parameter int ADDR_W = 12,
  parameter int DATA_W = 32,
  parameter int STRB_W = 4
) (
  input  logic                 aclk,
  input  logic                 aresetn,
  input  logic [ADDR_W-1:0]    awaddr,
  input  logic [2:0]           awprot,
  input  logic                 awvalid,
  output logic                 awready,
  input  logic [DATA_W-1:0]    wdata,
  input  logic [STRB_W-1:0]    wstrb,
  input  logic                 wvalid,
  output logic                 wready,
  output logic [1:0]           bresp,
  output logic                 bvalid,
  input  logic                 bready,
  input  logic [ADDR_W-1:0]    araddr,
  input  logic [2:0]           arprot,
  input  logic                 arvalid,
  output logic                 arready,
  output logic [DATA_W-1:0]    rdata,
  output logic [1:0]           rresp,
  output logic                 rvalid,
  input  logic                 rready,
  input  logic [3:0]           irq_src_i,
  output logic                 irq_o
);
```

top 只允许：

```systemverilog
logic        rst_n;
logic [3:0]  irq_sync;
logic        wr_valid, wr_ready;
logic [ADDR_W-1:0] wr_addr;
logic [DATA_W-1:0] wr_data;
logic [STRB_W-1:0] wr_strb;
logic [1:0]  wr_resp;
logic        rd_valid, rd_ready;
logic [ADDR_W-1:0] rd_addr;
logic [DATA_W-1:0] rd_data;
logic [1:0]  rd_resp;

reset_sync u_reset_sync (
  .clk_i  (aclk),
  .arst_ni(aresetn),
  .rst_ni (rst_n)
);

sync2_ff #(.WIDTH(4)) u_irq_sync (
  .clk_i (aclk),
  .rst_ni(rst_n),
  .d_i   (irq_src_i),
  .q_o   (irq_sync)
);

axi_lite_slave #(
  .ADDR_W(ADDR_W), .DATA_W(DATA_W), .STRB_W(STRB_W)
) u_axi_slave (
  .aclk    (aclk),
  .rst_ni  (rst_n),
  .awaddr  (awaddr),
  .awprot  (awprot),
  .awvalid (awvalid),
  .awready (awready),
  .wdata   (wdata),
  .wstrb   (wstrb),
  .wvalid  (wvalid),
  .wready  (wready),
  .bresp   (bresp),
  .bvalid  (bvalid),
  .bready  (bready),
  .araddr  (araddr),
  .arprot  (arprot),
  .arvalid (arvalid),
  .arready (arready),
  .rdata   (rdata),
  .rresp   (rresp),
  .rvalid  (rvalid),
  .rready  (rready),
  .wr_valid(wr_valid),
  .wr_addr (wr_addr),
  .wr_data (wr_data),
  .wr_strb (wr_strb),
  .wr_ready(wr_ready),
  .wr_resp (wr_resp),
  .rd_valid(rd_valid),
  .rd_addr (rd_addr),
  .rd_ready(rd_ready),
  .rd_data (rd_data),
  .rd_resp (rd_resp)
);

reg_block #(
  .ADDR_W(ADDR_W), .DATA_W(DATA_W), .STRB_W(STRB_W)
) u_reg_block (
  .aclk      (aclk),
  .rst_ni    (rst_n),
  .wr_valid  (wr_valid),
  .wr_addr   (wr_addr),
  .wr_data   (wr_data),
  .wr_strb   (wr_strb),
  .wr_ready  (wr_ready),
  .wr_resp   (wr_resp),
  .rd_valid  (rd_valid),
  .rd_addr   (rd_addr),
  .rd_ready  (rd_ready),
  .rd_data   (rd_data),
  .rd_resp   (rd_resp),
  .irq_sync_i(irq_sync),
  .irq_o     (irq_o)
);
```

top 禁止：

- 任何 `always_ff`/`always_comb` 功能逻辑；
- 任何额外的寄存器、FIFO、同步器、复位生成或流水级；
- 把 `irq_src_i` 直接接到 `reg_block`；
- 把 `aresetn` 直接接到功能触发器；
- 修改 `awprot`/`arprot` 的功能路径。

### 2.6 参数一致性

- `ADDR_W=12`、`DATA_W=32`、`STRB_W=4` 是本任务固定值。
- `ADDR_W` 必须为 12：当前解码只比较 `addr[11:5]`，更大的地址会别名到同一组
  寄存器；不要通过参数覆盖绕过 G1 映射。
- 要求 `STRB_W == DATA_W/8`；S5 用 lint/参数检查或在 top 加 elaboration-time
  检查（不引入功能逻辑）。
- 参数只用于复用；G1 契约按默认值检查。

---

## 3. 编码规则

### 3.1 语言与结构

- SystemVerilog-2012；可综合子集。
- 每个模块一个文件；端口用 `logic`；方向/位宽显式。
- 时序逻辑用 `always_ff @(posedge aclk or negedge rst_ni)`。
- 组合逻辑用 `always_comb`；所有输出在所有分支赋值，避免 latch。
- `unique case` 必须带 `default`；不要用 `full_case`/`parallel_case` pragma。
- 函数用 `function automatic`，循环边界为常数。
- 只使用 `parameter int`；不使用 `localparam` 存储可变状态。
- 常量：`OKAY=2'b00`、`SLVERR=2'b10`、`DECERR=2'b11`；用 `localparam`。

### 3.2 命名

- 端口：`*_i` 输入、`*_o` 输出；`aclk`、`aresetn`、`rst_ni` 固定。
- 寄存器：`*_q`；组合 sample：`*_s1`（明确不是 flop）；next-state：`*_next`/
  `*_d`；握手：`*_hs`。
- 低有效复位：`rst_ni`/`arst_ni`；top 内部 wire 统一 `rst_n`，端口统一 `rst_ni`。
- 稳定 ID/信号名保持英文；注释可以用中文，但标识符/日志英文。

### 3.3 复位/时钟写法

```systemverilog
always_ff @(posedge aclk or negedge rst_ni) begin
  if (!rst_ni) begin
    // 所有状态/流水线复位到 0
  end else begin
    // 正常更新
  end
end
```

- 不使用同步复位；`aresetn` 只进 `reset_sync`。
- 不使用 `initial` 生成可综合逻辑；不使用 `#delay`、`$display`、`$finish`。
- 不使用 `force`/`release`、`interface`/`modport`、class、动态数组、队列。
- 不使用门控时钟；不使用 negedge 逻辑（除复位）。
- **所有** stage-1/control 和 output-stage 寄存器由 `rst_ni` 异步复位；`rdata_s1`/
  `rresp_s1` 是组合 sample，不需要 reset。

### 3.4 组合逻辑

- `always_comb` 块内不要写时序状态；不要对同一个信号多驱动。
- 读 mux/解码的默认值必须覆盖未映射/非法地址。
- `irq_o` 是组合输出；不要加寄存器或毛刺过滤。
- `wr_valid` 是 T 的同周期写请求；不要寄存成脉冲。
- `rdata_s1`/`rresp_s1` 是 T+1 组合 sample；不要加 flop。
- `bvalid_d1_q`/`rvalid_s1_q` 是 one-cycle pulse；不得保持、不得 alias 到顶层。

### 3.5 未使用信号

- `awprot`/`arprot` 在 `axi_lite_slave` 内 sink：

```systemverilog
logic unused_prot;
assign unused_prot = ^{awprot, arprot};
```

- `rd_ready` 在 `axi_lite_slave` 内 sink（恒为 `rst_ni`，不参与 `rd_valid`）：

```systemverilog
logic unused_rd_ready;
assign unused_rd_ready = rd_ready;
```

- `rd_valid` 在 `reg_block` 内 sink：

```systemverilog
logic unused_rd_valid;
assign unused_rd_valid = rd_valid;
```

- sink 只用于 lint/综合；不得进入功能路径。
- 如果 Verilator 对 sink 本身报 `UNUSEDSIGNAL`，在 sink 附近使用
  `/* verilator lint_off UNUSEDSIGNAL */` / `lint_on`，或 lint waiver 文件精确
  匹配；不得关闭全局 `UNUSEDSIGNAL`。

---

## 4. Lint 与综合检查

### 4.1 Verilator lint

建议命令（S5 根据 `rtlctl` 实际 target 调整）：

```bash
verilator --lint-only -Wall \
  --top-module axi_lite_regfile \
  rtl/core/sync2_ff.sv \
  rtl/core/reset_sync.sv \
  rtl/core/axi_lite_slave.sv \
  rtl/core/reg_block.sv \
  rtl/core/axi_lite_regfile.sv
```

必须为 0 error。重点检查：

| 检查 | 期望 |
|---|---|
| `LATCH` | 0；所有组合输出完整赋值。 |
| `MULTIDRIVEN` | 0；每个信号一个驱动。 |
| `UNDRIVEN` | 0；所有内部信号/输出有驱动。 |
| `WIDTH` | 0；显式位宽匹配。 |
| `CASEINCOMPLETE` | 0；`unique case` 有 default。 |
| `UNUSEDSIGNAL` | 只允许 `awprot`/`arprot`/`rd_ready`/`rd_valid` 的文档化 sink；其他必须清零。 |
| `BLKSEQ` | 0；时序块只用非阻塞赋值。 |
| `COMBDLY` | 0；组合块无延迟。 |
| `SYNCASYNCNET` | 0；同一信号不在同步/异步复位中混用。 |
| `PINMISSING` | 0；所有实例端口连接。 |

Waiver 策略：

- 只允许对 `awprot`/`arprot`/`rd_ready`/`rd_valid` 的 unused sink 做精确 waiver；
  理由写在 S5 manifest 或 lint waiver 文件。
- 禁止 waiver `LATCH`、`MULTIDRIVEN`、`UNDRIVEN`、`WIDTH`、`CASEINCOMPLETE`、
  `BLKSEQ`、`COMBDLY`。
- `ASYNC_REG` 是综合属性；Verilator 可能忽略或报 `UNUSED`，不作为功能 waiver。

### 4.2 Yosys 综合检查

建议命令（S5 根据实际 target 调整）：

```bash
yosys -p '
  read_verilog -sv rtl/core/sync2_ff.sv
  read_verilog -sv rtl/core/reset_sync.sv
  read_verilog -sv rtl/core/axi_lite_slave.sv
  read_verilog -sv rtl/core/reg_block.sv
  read_verilog -sv rtl/core/axi_lite_regfile.sv
  synth -top axi_lite_regfile
  check -assert
  stat
'
```

检查：

- 无 `$dlatch`/latch；无 `MULTIDRIVEN`；无 `UNDRIVEN`；无组合环。
- `check -assert` 通过；`stat` 记录 FF/LUT 估算，与 S2 的 **201 FF / 340 LUT4**
  预算对照（±20%）。
- `ASYNC_REG` 属性：Yosys 通常忽略未知属性；若工具报错，按工具要求处理，但
  不得删除功能逻辑或改变 2FF 结构。不得用 `-noattr` 掩盖其他问题。
- 综合报告写入 `S5_rtl/evidence/`，不进 `outputs`。

### 4.3 结构检查（CDC/RDC）

- 顶层只有一个时钟端口 `aclk`。
- `irq_src_i` 的 fanout 只有 `u_irq_sync.d_i`。
- `aresetn` 的 fanout 只有 `u_reset_sync.arst_ni`。
- `rst_n` 的 driver 只有 `u_reset_sync`。
- `u_irq_sync`/`u_reset_sync` 内部两级之间无组合逻辑。
- 没有其他 `always_ff` 使用 `irq_src_i` 或 `aresetn` 作为时钟/复位。
- `irq_sync` 只来自 `u_irq_sync.q_o`；`reg_block` 不使用原始 `irq_src_i`。
- `bvalid`/`rvalid` 只来自 `bvalid_q`/`rvalid_q`；`bvalid_d1_q`/`rvalid_s1_q`
  不直接驱动顶层输出。
- `rdata_s1`/`rresp_s1` 是组合 sample，不是 flop；`rd_valid=rvalid_s1_q`。
- `wr_busy_q`/`rd_busy_q` 从 T 覆盖到 B/R 握手；T+1/T+2 READY=0。

这些检查可以由 S5/S6 的脚本或 lint 规则实现；S8 审计。

---

## 5. 验证钩子

### 5.1 钩子 ID 与信号

| 钩子 | 信号/断言 | 用途 | 暴露方式 |
|---|---|---|---|
| `VH-TOP-01` | 顶层端口列表、`u_reset_sync.rst_ni`、`irq_src_i` fanout、`aresetn` fanout | 接口/单时钟/CDC 结构 | lint/脚本/层次化路径 |
| `VH-RST-01` | `u_reset_sync.q1_q`、`q2_q`、`rst_n`、`aresetn` fanout；`aresetn=0` 时无需 `aclk` 即 `rst_n=0`，释放恰好 2 个 `aclk` 沿 | 异步置位、2FF 释放、复位扇出 | 层次化路径/波形/formal |
| `VH-PROT-01` | `awprot`/`arprot` 各 8 值 × 读/写 × mapped/RO/unmapped；`u_axi_slave.unused_prot` 是唯一消费者；响应/数据/状态不变 | PROT 忽略（`F-008`） | 定向 TB/覆盖/结构检查 |
| `VH-CDC-01` | `dut.u_irq_sync.ff1_q`、`ff2_q`；`dut.irq_sync` | 2FF 结构、无旁路 | 层次化路径/断言 |
| `VH-AXI-01` | `u_axi_slave.aw_pending_q`、`w_pending_q`、`wr_busy_q`、`bvalid_d1_q`、`bvalid_q`、`awready`、`wready`、`aw_hs`、`w_hs` | 写通道状态、READY/busy、1 outstanding | 层次化路径/断言 |
| `VH-AXI-02` | `u_axi_slave.rd_busy_q`、`araddr_q`、`rvalid_s1_q`、`rvalid_q`、`arready`、`ar_hs`、`rd_valid` | 读通道状态/AR 握手/采样 | 层次化路径/断言 |
| `VH-AXI-03` | `bvalid`/`bresp` 稳定、`rvalid`/`rdata`/`rresp` 稳定、响应计数 | 协议不变量 | SVA/formal |
| `VH-AXI-04` | 同拍 AW+W、AW 先到、W 先到、B/R 反压 | 顺序/并发覆盖 | 定向 TB/覆盖点 |
| `VH-AXI-05` | `rst_n`、READY/VALID/载荷复位窗口、事务中复位、流水线复位 | 复位行为 | 定向 TB/formal |
| `VH-AXI-06` | 写 T→T+2、读 T→T+1 数据→T+2 RVALID；T+1 无 B/R | 2-cycle 响应 | 定时断言/波形 |
| `VH-AXI-07` | `bvalid_d1_q`/`rvalid_s1_q` one-cycle pulse；`bvalid_q`/`rvalid_q` output stage；no alias | 流水线阶段 | 断言/覆盖/结构检查 |
| `VH-AXI-08` | T 写对 T+1 采样可见；T+1 写 pre-edge；W1C/IRQ/STATUS 同理 | read-after-write | 定向 TB/formal |
| `VH-AXI-09` | `wr_busy_q`/`rd_busy_q` 覆盖 T→B/R 握手；T+3 下一请求；0.333/0.667 | busy/吞吐 | 定时断言/覆盖 |
| `VH-REG-01` | `u_reg_block.wr_word`、`wr_mapped`、`wr_ro`、`wr_resp`、`rd_word`、`rd_mapped`、`rd_resp` | 解码/响应/错误优先级 | 层次化路径/断言 |
| `VH-REG-02` | `rd_data_mux`、`scratch_q`、`scratch2_q`、`ctrl_enable_q`、`irq_status_q`、`irq_enable_q` | 读 mux/常量/STATUS | 层次化路径/TB |
| `VH-REG-03` | `wr_strb` 字节合并、`ctrl_enable_q`、`irq_enable_q`、`scratch_q`、`scratch2_q` | 字节选通/子字寄存器 | 定向 TB/断言 |
| `VH-REG-04` | `u_reg_block.irq_clear`、`irq_rising`、`irq_status_q` | W1C/set-wins | 定向 TB/formal |
| `VH-REG-05` | `rd_data` 与 `wr_valid`/`wr_data`/`wr_strb` 无关；读前后状态快照 | read-after-write/无读副作用 | formal/TB |
| `VH-EN-01` | `ctrl_enable_q`、`irq_o`、`irq_status_q`、`irq_enable_q`；`CTRL.ENABLE=0/1` × mapped RW 读写/W1C/IRQ set/clear | ENABLE 不门控（`F-040`） | 定向 TB/覆盖/断言 |
| `VH-ERR-01` | DECERR/SLVERR 读/写前后状态快照（所有寄存器、IRQ_STATUS/IRQ_ENABLE/irq_o） | 错误访问无副作用（`F-047`） | 定向 TB/快照断言 |
| `VH-IRQ-01` | `u_irq_sync.ff1_q`/`ff2_q`、`u_reg_block.ff2_q`、`irq_rising` | 2FF 边沿检测 | 层次化路径/formal |
| `VH-IRQ-02` | `u_reg_block.arm_count_q`、`armed_q` | per-bit arming/第三个沿 | 定向 TB/formal |
| `VH-IRQ-03` | `irq_o` 方程、`irq_enable_q`、`irq_status_q`、`STATUS[1]` | 粘滞/屏蔽/组合输出 | SVA/TB/formal |
| `VH-LINT-01` | Verilator/Yosys 报告 | lint/综合质量 | S5/S8 证据 |

### 5.2 断言清单（S6/S4 实现）

| ID | 断言 | 类型 |
|---|---|---|
| `A-AXI-01` | `!rst_n -> (awready==0 && wready==0 && arready==0 && bvalid==0 && rvalid==0)` | 复位 |
| `A-AXI-02` | `awready == (rst_n && !aw_pending_q && !wr_busy_q)`；`wready == (rst_n && !w_pending_q && !wr_busy_q)`；`arready == (rst_n && !rd_busy_q)` | 结构/形式 |
| `A-AXI-03` | `awready`/`wready`/`arready` 的组合逻辑不引用 `awvalid`/`wvalid`/`arvalid`（结构检查或 formal dependency check） | 协议 |
| `A-AXI-04` | `bvalid && !bready |=> bvalid && $stable(bresp)` | 稳定性 |
| `A-AXI-05` | `rvalid && !rready |=> rvalid && $stable(rdata) && $stable(rresp)` | 稳定性 |
| `A-AXI-06` | `bvalid` 只在同一次写 AW+W 握手后置位；`rvalid` 只在 AR 握手后置位 | 协议 |
| `A-AXI-07` | 每个被接受写恰好一个 B；每个被接受读恰好一个 R | 计数/形式 |
| `A-AXI-08` | 写：`wr_valid` 在较晚握手沿 T 为 1；`bvalid_d1_q` 在 T+1 为 1；`bvalid_q`/`bvalid` 在 T+2 为 1；T+1 周期 `bvalid==0` | 2-cycle 写 |
| `A-AXI-09` | 读：`ar_hs` 在 T；`rvalid_s1_q`/`rd_valid` 在 T+1 为 1；`rvalid` 在 T+2 为 1；T+1 周期 `rvalid==0` | 2-cycle 读 |
| `A-AXI-10` | `ar_hs \|-> rd_ready`；`(aw_hs \|\| w_hs) \|-> wr_ready`（防止 ready 未就绪时握手丢请求） | 集成契约 |
| `A-AXI-11` | `wr_busy_q`/`rd_busy_q` 覆盖 T→B/R 握手；T+1/T+2 `awready/wready/arready==0`；握手后下一拍 READY=1（T+3） | busy/吞吐 |
| `A-AXI-12` | `bvalid==bvalid_q`；`rvalid==rvalid_q`；`bresp==bresp_q`；`rdata==rdata_q`；`rd_valid==rvalid_s1_q`；`bvalid_d1_q`/`rvalid_s1_q` 不是顶层输出 | no alias |
| `A-AXI-13` | `bvalid_d1_q` 和 `rvalid_s1_q` 每个请求只宽 1 拍；`bvalid_d1_q \|-> ##1 !bvalid_d1_q`；`rvalid_s1_q \|-> ##1 !rvalid_s1_q` | pulse |
| `A-AXI-14` | `bvalid_d1_q`/`rvalid_s1_q` 不得与 `bvalid_q`/`rvalid_q` 同拍为 1 | pipeline stage |
| `A-AXI-15` | 内/外部复位清 `wr_busy_q`/`rd_busy_q`/`bvalid_d1_q`/`bresp_d1_q`/`bvalid_q`/`bresp_q`/`rvalid_s1_q`/`rvalid_q`/`araddr_q`/`rdata_q`/`rresp_q`；释放后无陈旧 B/R | 流水线复位 |
| `A-AXI-16` | T 写对 T+1 读数据采样可见；T+1 写与采样同沿时读返回 pre-edge 旧值（含 W1C/IRQ/STATUS） | read-after-write |
| `A-REG-01` | `wr_mapped` 的 8 个偏移 one-hot；`!wr_mapped` 的写无副作用 | 解码 |
| `A-REG-02` | `!wr_mapped ? wr_resp==DECERR : wr_ro ? wr_resp==SLVERR : wr_resp==OKAY` | 响应 |
| `A-REG-03` | `rd_mapped ? rd_resp==OKAY : rd_resp==DECERR`；错误读 `rd_data==0` | 响应 |
| `A-REG-04` | `wr_ok` 只对 mapped、非 RO 写有效；RO 写无副作用 | 副作用 |
| `A-REG-05` | `irq_status_q` next == `(irq_status_q & ~irq_clear) \| irq_rising`；`irq_rising = irq_sync_i & ~ff2_q & armed_q`；W1C `irq_clear` 不能置位 | W1C |
| `A-REG-06` | 同沿同 bit set=1、clear=1 时 `irq_status_q` next == `(status & ~clear) \| rising` == 1（set 胜） | W1C |
| `A-REG-07` | `irq_o == (rst_n && ((irq_status_q & irq_enable_q) != 0))` | IRQ |
| `A-REG-08` | `rd_data` 在 `wr_valid`/`wr_data`/`wr_strb` 变化时保持不变（同地址、同状态）；T 写在 T+1 采样可见、T+1 写 pre-edge | read-after-write |
| `A-PROT-01` | 8 种 `awprot`/`arprot` 值不改变响应、读数据或寄存器状态；`unused_prot` 是唯一结构消费者 | PROT（`F-008`） |
| `A-EN-01` | `CTRL.ENABLE=0/1` 不门控 AXI 访问、寄存器读写、W1C 或 IRQ；只有 `STATUS[0]` 随 ENABLE 变化 | ENABLE（`F-040`） |
| `A-ERR-01` | DECERR/SLVERR 读/写前后状态快照一致；`IRQ_STATUS`/`IRQ_ENABLE`/`irq_o` 不变 | 错误副作用（`F-047`） |
| `A-IRQ-01` | `ff2_q` 是 `irq_sync_i` 的上一拍；`irq_rising == irq_sync_i & ~ff2_q & armed_q` | 边沿 |
| `A-IRQ-02` | `arm_count_q` 饱和于 2；前两个沿不置 `armed_q`；第三个沿起 `armed_q \|= ~irq_sync_i` | arming |
| `A-IRQ-03` | 复位后 `armed_q==0`；高穿复位的 bit 保持 unarmed，直到 current `irq_sync_i==0` | arming |
| `A-IRQ-04` | `IRQ_ENABLE=0` 时 `irq_status_q` 仍可置位；只有 `irq_o` 被屏蔽 | 屏蔽 |
| `A-CDC-01` | `irq_src_i` 只出现在 `u_irq_sync.d_i`；`aresetn` 只出现在 `u_reset_sync.arst_ni` | 结构 |

### 5.3 覆盖点候选（S4 形式化）

- 2-cycle 写：T 同拍 AW+W、AW 先、W 先；T+1 `bvalid=0`；T+2 `bvalid=1`；
  T+2 B 握手、T+2 B 反压、T+3 下一请求。
- 2-cycle 读：T AR；T+1 `rd_valid=1`/`rvalid=0`；T+2 `rvalid=1`；T+2 R 握手、
  T+2 R 反压、T+3 下一请求。
- pulse：`bvalid_d1_q`/`rvalid_s1_q` 每请求恰好 1 拍；不保持、不 alias。
- busy：`wr_busy_q`/`rd_busy_q` 覆盖 T/T+1/T+2；握手后 T+3 清 0。
- read-after-write：T 写 → T+1 读采样可见；T+1 写 → pre-edge 旧值；
  SCRATCH/CTRL/STATUS/IRQ_STATUS/IRQ_ENABLE 各地址。
- B/R 反压：`bready`/`rready` 0/1 随机、长时间 0、T+2 释放、T+3 释放。
- 响应类型：OKAY/SLVERR/DECERR；读错误 `rdata=0`。
- 字节选通：16 种 `wstrb` × SCRATCH/SCRATCH2/CTRL/IRQ_ENABLE/IRQ_STATUS。
- 地址：8 个映射偏移、非对齐、未映射、边界 `0x01C`/`0x020`/`0xFFF`。
- IRQ：armed/unarmed、`ff2` 0→1、高穿复位、清除后保持高、W1C 同沿 set。
- 复位：空闲复位、W_AW_PENDING/W_W_PENDING 复位、W_B_DELAY 复位、
  W_B_PENDING 复位、R_SAMPLE 复位、R_PENDING 复位、T/T+1/T+2 事务中复位；
  `aresetn` 在 `aclk` 停止时置低，2 个 `aclk` 沿释放（`VH-RST-01`）。
- PROT：`awprot`/`arprot` 各 8 值 × 读/写 × mapped/RO/unmapped，响应/数据/状态
  不变（`VH-PROT-01`）。
- `CTRL.ENABLE=0/1` × mapped RW 读写 / W1C / IRQ set/clear（`VH-EN-01`）。
- DECERR/SLVERR × 读/写，前后状态快照（`VH-ERR-01`）。
- 同沿读写：同地址、不同地址、同沿 W1C/IRQ set、同沿 STATUS 读。

覆盖模型从 `F-001`…`F-057` 派生，不从 RTL 派生；S4 负责最终
`VF-xxx`/`VC-xxx` 映射。

---

## 6. 需求追踪

完整的 `F-001`…`F-057` 到模块和钩子的映射在 `microarch.md` §13。S5/S6 不应
新增未映射的功能；如果实现需要偏离本文档，先回 S3/S2。

重点强化/新增的钩子：

- `F-017`/`F-055`/`F-056` → `VH-AXI-06`（2-cycle 时序）、`VH-AXI-07`
  （pulse/output stage）；
- `F-018` → `VH-AXI-08`（read-after-write T/T+1）、`VH-REG-05`；
- `F-057` → `VH-AXI-09`（busy/T+3/吞吐）；
- `F-003` → `VH-RST-01`（异步置位/2FF 释放/扇出）；
- `F-008` → `VH-PROT-01`（8 值 PROT 扫描）；
- `F-040` → `VH-EN-01`（ENABLE=0/1 × 访问/W1C/IRQ）；
- `F-047` → `VH-ERR-01`（错误前后状态快照）。

这些钩子在第 5.1 节定义，S4 可直接映射到 `VF-xxx`。

---

## 7. 所有权边界

| 阶段/角色 | 可写 | 不可写 |
|---|---|---|
| S3 `microarchitect` | `S3_microarch/**` | RTL、TB、spec、regmap、S4-S8 |
| S5 `rtl-designer` | `S5_rtl/rtl/core/**`、`S5_rtl/evidence/**`、`S5_rtl/manifest.yaml` | S1-S4、S6-S8、其他任务 |
| S4 `verif-planner` | `S4_vplan/**` | RTL、TB、S1-S3 |
| S6 `tb-engineer` | `S6_tb/**` | RTL、spec、微架构 |
| S7 `debug-engineer` | `S7_debug/**`（patch 形式） | RTL/TB 直接修改 |
| S8 `signoff-auditor` | `S8_signoff/**`、`deliver/**` | 设计源文件 |

跨域修改：写 patch/提案，由 owner 应用。接口/寄存器/响应延迟变更回 G1；模块边界/
CDC 放置/流水级数变更回 S2；must-pass 范围变更回 G3。

---

## 8. 风险与返工点

| 模块/区域 | 返工风险 | 原因 | 缓解 |
|---|---|---|---|
| `axi_lite_slave` 2-cycle 流水 | 高 | T/T+1/T+2 少一级/多一级；pulse 保持/alias | `fsm.md` 表 + `VH-AXI-06/07` formal/定向；先写 timing 断言。 |
| `axi_lite_slave` flags/优先级 | 高 | 同拍 AW+W、AW/W 先到、`wr_valid` 消费优先级 | `fsm.md` 表 + formal 不变量 + 定向测试。 |
| `wr_busy_q`/`rd_busy_q` 覆盖 | 高 | 覆盖不完整会接受第二个同通道请求 | busy 从 T 到 B/R 握手；`VH-AXI-09`；T+3 断言。 |
| `reg_block` IRQ arming | 中-高 | 第三个沿、current `ff2`、per-bit、高穿复位边界 | `model.py` 对比 + `VH-IRQ-01/02` 定向/formal。 |
| `reg_block` W1C/set-wins | 中 | 同沿 set/clear 优先级 | 单表达式 `(status & ~clear) \| rising`（set-priority；set=1、clear=1 -> 1）+ `VH-REG-04`。 |
| read-after-write 采样沿 | 高 | T/T+1 可见性写错 | `VH-AXI-08` formal/TB；T 写可见、T+1 pre-edge。 |
| 读 mux/解码 | 中 | 关键路径；T+1 采样 | 独立解码、读 mux 不接写请求；`timing.md` 路径 1/2。 |
| 流水线复位 | 中 | 复位后陈旧 B/R | 所有 stage/busy 由 `rst_ni` 复位；`VH-AXI-05/07`。 |
| 未使用 PROT/`rd_valid` | 低 | lint 噪声 | 文档化 sink/waiver；不关闭全局 warning。 |
| `sync2_ff`/`reset_sync` | 低 | 结构简单，但容易被“优化”掉 | 结构检查 + `ASYNC_REG` + 不增加/不旁路。 |
| 未来多 outstanding/突发 | 高 | 当前 1-deep + 2-stage 无 FIFO | 回 S2，增加 FIFO/skid buffer；不在 S5 私改。 |

---

## 9. S5 实现顺序建议

1. `sync2_ff.sv`、`reset_sync.sv`：先 lint，确认 2FF 结构和属性。
2. `axi_lite_slave.sv`：先实现 AW/W 捕获和 `wr_valid`（T），再加写 stage-1 /
   output stage / `wr_busy_q`；然后读 `araddr_q` / `rvalid_s1_q` / output stage /
   `rd_busy_q`。按 `fsm.md` 的状态表逐条对照。
3. `reg_block.sv`：先解码/读 mux，再寄存器/字节合并，再 W1C/IRQ/arming；单独
   lint + 小 formal。
4. `axi_lite_regfile.sv`：只连线；顶层 lint/综合。
5. 运行 Verilator/Yosys，记录报告；与 S2 的 201 FF / 340 LUT4 预算对照。
6. 把 S5 证据写入 `S5_rtl/evidence/`，更新 S5 manifest；不要改 S3 文件。
