# 微架构：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S3_microarch` |
| Gate | `G2` |
| Owner | `microarchitect` |
| Status | Ready for G2 review |
| Version | 3 |
| Inputs | `../S1_spec/spec.md`（F-001…F-057）、`../S1_spec/regmap.yaml`、`../S1_spec/model.py`、`../S1_spec/open_questions.md`、`../S2_arch/architecture.md`、`../S2_arch/decision.md`、`../S2_arch/grill.md` |
| Companion artifacts | `fsm.md`、`timing.md`、`coding_plan.md`、`grill.md` |

本文档在重新批准的 G1（固定 2-cycle 响应、read-after-write at the AR edge）和重新
基线的 S2 方案 B 内，冻结可实现的微架构。S3 不写 RTL、不改任何 `F-xxx` 需求，也不
改变顶层端口、寄存器映射、响应编码或错误优先级。

---

## 1. 目的、冻结边界与实现选择

### 1.1 选定实现

采用 S2 方案 B，并加入固定 2-stage 响应流水线：

```text
axi_lite_regfile (top, wiring only)
├─ u_reset_sync : reset_sync
│    aresetn ──► 2FF reset synchronizer ──► rst_ni
├─ u_irq_sync   : sync2_ff #(.WIDTH(4))
│    irq_src_i[3:0] ──► ff1 ──► ff2 ──► irq_sync[3:0]
├─ u_axi_slave  : axi_lite_slave
│    AXI4-Lite 五通道握手、AW/W 独立捕获、2-stage B/R 流水线、
│    araddr_q/rdata_s1、wr_busy_q/rd_busy_q、reset/READY gating、
│    同周期写请求（T）
└─ u_reg_block  : reg_block
     地址解码、寄存器、读 mux、写副作用、W1C、IRQ 边沿/arming、irq_o
```

### 1.2 S3 冻结的内容

- 写通道：`W_IDLE`、`W_AW_PENDING`、`W_W_PENDING`、`W_B_DELAY`（T+1）、
  `W_B_PENDING`（T+2）；`wr_busy_q`、`bvalid_d1_q`、`bresp_d1_q`、
  `bvalid_q`、`bresp_q` 的精确更新见 §5.6、§5.7 和 `fsm.md`。
- 读通道：`R_IDLE`、`R_SAMPLE`（T+1）、`R_PENDING`（T+2）；`rd_busy_q`、
  `araddr_q`、`rvalid_s1_q`、`rdata_s1`/`rresp_s1`（组合）、`rdata_q`/
  `rresp_q`/`rvalid_q` 的精确更新见 §5.6、§5.7 和 `fsm.md`。
- `reg_block` 的地址解码、响应生成、读 mux、字节合并、W1C 清除和 IRQ
  edge/arming 的逐周期更新方程见 §6、§8、§9。
- `sync2_ff` 与 `reset_sync` 的两级触发器结构、属性和复位语义见 §5.4、§5.5。
- 顶层只做实例化和连线，不含功能逻辑。
- 时序预算、关键路径和 2-cycle 响应论证见 `timing.md`。
- 文件、参数、端口、编码规则、lint/synth 检查和验证钩子见 `coding_plan.md`。

### 1.3 不在 S3 范围

- 不写 RTL、TB、SVA 文件或形式脚本；这些属于 S5/S6。
- 不改变 G1 的端口列表、寄存器映射、响应编码、错误优先级、W1C/IRQ 语义。
- 不改变 S2 的模块边界、两条 CDC 路径的位置、1-deep 捕获 + 2-stage 流水结构。
- 不实现 AXI4 突发、ID、QoS、Region、多 outstanding、低功耗、DFT、STA。

### 1.4 实现假设

- 主机遵守 AXI4-Lite：VALID 与载荷在 READY 前稳定；内部复位期间不驱动 VALID；
  `bready`/`rready` 可以任意时刻为 1。
- 同通道最多 1 个 outstanding；主机不会在 B/R 完成前发起同通道第二个事务。
- `reg_block` 的 `wr_ready`/`rd_ready` 恒为 `rst_ni`，因此内部请求无等待状态。
- 固定 2-cycle 响应：写副作用 T、`bvalid` T+2；读地址 T、数据 T+1、
  `rvalid` T+2；每通道约 3 cycles/事务。
- 时钟频率、面积、功耗无硬目标；`timing.md` 的数字是估算，不声称 timing closure。
- 工具链为 OSS CAD Suite（Verilator/Yosys/SBY）；RTL 使用可综合的
  SystemVerilog-2012 子集。

---

## 2. 顶层框图

```text
                         ┌─────────────────────────────────────────────────────┐
                         │                 axi_lite_regfile                    │
                         │                                                     │
  aresetn ───────────────┼──► u_reset_sync ──► rst_ni ──┬──┬──┬──┬──┐           │
                         │      (2FF reset sync)        │  │  │  │  │           │
  irq_src_i[3:0] ────────┼──► u_irq_sync ──► irq_sync ──┼──┼──┼──┼──┼──┐        │
                         │      sync2_ff #(4)           │  │  │  │  │  │        │
                         │                              │  │  │  │  │  │        │
  AXI4-Lite AW/W/B ──────┼──► u_axi_slave ──wr_*───────►│  │  │  │  │  │        │
  AXI4-Lite AR/R   ◄─────┼──◄  2-stage B/R  ◄─rd_*──────┤  │  │  │  │  │        │
                         │      │  wr_busy_q/rd_busy_q  │  │  │  │  │  │        │
                         │      └── awready/wready/arready/bvalid/rvalid ...     │
                         │                              │  │  │  │  │  │        │
                         │                        ┌─────▼──▼──▼──▼──┘  │        │
                         │                        │   u_reg_block       │        │
                         │                        │  decode / regs /    │        │
                         │                        │  W1C / IRQ / irq_o  │        │
                         │                        └──────────┬──────────┘        │
                         │                                   │ irq_o               │
  irq_o ◄────────────────┼───────────────────────────────────┘                     │
                         └─────────────────────────────────────────────────────────┘
```

连线约束：

- `aresetn` 只连到 `u_reset_sync.arst_ni`。
- `irq_src_i` 只连到 `u_irq_sync.d_i`。
- `u_reset_sync.rst_ni` 只扇出到 `u_axi_slave.rst_ni`、`u_reg_block.rst_ni`、
  `u_irq_sync.rst_ni`。
- `u_irq_sync.q_o` 只连到 `u_reg_block.irq_sync_i`。
- `u_reg_block.irq_o` 只连到顶层 `irq_o`。
- 顶层不包含 `always_ff`/`always_comb`/`assign` 功能逻辑；只允许实例化、端口连线
  和 lint sink（见 `coding_plan.md`）。

---

## 3. 模块划分与职责

| 模块 | 文件 | 类型 | 职责 | 关键状态 | 主要需求 |
|---|---|---|---|---|---|
| `axi_lite_regfile` | `rtl/core/axi_lite_regfile.sv` | top | 端口、四个实例、内部连线、lint sink | 无 | `F-001`、`F-002`、`F-008`、`F-009`、`F-050` 的结构部分 |
| `reset_sync` | `rtl/core/reset_sync.sv` | 同步单元 | `aresetn` 异步置低、2FF 同步释放内部 `rst_ni` | `q1_q`、`q2_q` | `F-003`、`F-005`、`F-052` |
| `sync2_ff #(WIDTH)` | `rtl/core/sync2_ff.sv` | 同步单元 | 通用 2FF 数据同步器；本任务 `WIDTH=4` 同步 `irq_src_i` | `ff1_q`、`ff2_q` | `F-009`、`F-045`、`F-051`、`F-050` 的结构部分 |
| `axi_lite_slave` | `rtl/core/axi_lite_slave.sv` | 协议/流水控制 | AXI4-Lite 五通道握手、AW/W 独立捕获、2-stage B/R 流水线、`araddr_q`/`rdata_s1`、`wr_busy_q`/`rd_busy_q`、reset/READY gating、同周期写请求 | `aw_pending_q`、`w_pending_q`、`wr_busy_q`、`bvalid_d1_q`、`bvalid_q`、`rd_busy_q`、`rvalid_s1_q`、`rvalid_q`、捕获/响应寄存器 | `F-005`…`F-007`、`F-010`…`F-019`、`F-026`、`F-046`、`F-052`（READY 部分）、`F-055`、`F-056`、`F-057` |
| `reg_block` | `rtl/core/reg_block.sv` | 功能/存储 | 地址解码、寄存器状态、读 mux、写副作用、W1C、IRQ 边沿/arming、`irq_o` | 寄存器、`ff2_q`、`armed_q`、`arm_count_q` | `F-004`、`F-020`…`F-045`、`F-047`…`F-049`、`F-051`（边沿/arming）、`F-053`、`F-054` |

设计约束：

- 协议/流水与功能分离：AXI 握手、2-stage B/R、busy 只在 `axi_lite_slave`；
  地址解码、寄存器语义和 IRQ 只在 `reg_block`。
- 两条 CDC 路径是两个命名实例，不埋进功能块；结构检查只依赖顶层实例和端口。
- `sync2_ff` 不做边沿检测、不做 arming、不做复位同步；`reset_sync` 不复用
  `sync2_ff`。
- 每个模块单独 lint，顶层再做集成 lint 和综合。

---

## 4. 时钟、复位与 CDC

### 4.1 时钟

| 时钟 | 频率 | 源 | 域 | 说明 |
|---|---|---|---|---|
| `aclk` | 无硬目标 | 顶层输入 | 唯一时钟域 | 所有功能触发器、同步器、流水线寄存器、复位同步器都在 `aclk` 上升沿更新。 |

- 没有生成时钟、门控时钟、第二个时钟域。
- `awprot`/`arprot` 是同步输入，被忽略，不属于 CDC。

### 4.2 复位

| 项目 | 实现 |
|---|---|
| 复位源 | `aresetn`，低有效。 |
| 置位 | 异步。`reset_sync` 两级触发器由 `aresetn` 异步清 0；`rst_ni` 立即为 0，不要求 `aclk` 翻转。 |
| 释放 | 同步。`aresetn=1` 后第 1 个 `aclk` 沿 `q1_q=1`；第 2 个沿 `q2_q=1`，`rst_ni=1`。 |
| 扇出 | `rst_ni` 到 `u_axi_slave`、`u_reg_block`、`u_irq_sync`；不再生成其他复位。 |
| 触发器复位 | 所有功能触发器、stage-1/control 和 output-stage 寄存器使用 `rst_ni` 异步复位；复位值见第 12 节和 `regmap.yaml`。 |
| 流水线复位 | `wr_busy_q`、`rd_busy_q`、`bvalid_d1_q`、`bresp_d1_q`、`bvalid_q`、`bresp_q`、`araddr_q`、`rvalid_s1_q`、`rdata_q`、`rresp_q`、`rvalid_q` 全部清 0；`rdata_s1`/`rresp_s1` 是组合 sample，不是 flop。 |
| 事务中止 | `rst_ni=0` 时所有 pending/valid/busy 和流水线状态异步清 0；不产生 B/R；主机在释放后重试。 |
| IRQ 复位 | `sync2_ff` 两级清 0；`ff2_q=0`、`armed_q=0`、`arm_count_q=0`、`irq_status_q=0`。 |

### 4.3 CDC 路径

| 路径 | 源 | 目的 | 结构 | 实例 | 延迟 | 约束 |
|---|---|---|---|---|---|---|
| IRQ 数据 | `irq_src_i[3:0]`（异步） | `aclk` 域 | `irq_src_i -> ff1 -> ff2`；边沿检测在 `reg_block` 用 `ff2` 与 `ff2_q` | `u_irq_sync : sync2_ff #(4)` | `ff2` 在输入高后 2 个 `aclk` 采样变高；已 armed 时 raw high 到 status set 约 2–3 周期 | 级间无组合逻辑；`ASYNC_REG`；对 `irq_src_i` 设 false path 或 max delay（见 `timing.md`） |
| 复位释放 | `aresetn`（异步） | `aclk` 域 | 2FF reset synchronizer，异步置位、同步释放 | `u_reset_sync : reset_sync` | 释放延迟 2 个 `aclk` 沿 | 级间无组合逻辑；不复用 `sync2_ff`；复位不是数据 CDC |
| 其他 | — | — | 不允许 | — | — | 结构检查：无其他 CDC、同步器或异步 FIFO |

### 4.4 RDC 规则

- `aresetn` 只进入 `u_reset_sync.arst_ni`；不直接复位任何功能触发器。
- `rst_ni` 只由 `u_reset_sync` 驱动；不得在 top 或子模块中生成第二个复位。
- `irq_src_i` 只进入 `u_irq_sync.d_i`；`reg_block`/`axi_lite_slave` 不使用原始
  `irq_src_i`。
- `sync2_ff` 两级之间、`reset_sync` 两级之间不得插入组合逻辑。
- 4-bit IRQ 是逐 bit 独立 level 信号，每 bit 独立 2FF；不需要位间一致性或格雷码。
- CDC 不能靠注释处理；S4/S6 必须有结构检查和 formal/assertion 证据。

---

## 5. 模块接口

### 5.1 顶层端口（与 G1 完全一致）

| 信号 | 方向 | 位宽 | 时钟/复位域 | 复位值 | 说明 |
|---|---|---:|---|---|---|
| `aclk` | input | 1 | Clock | N/A | 唯一时钟。 |
| `aresetn` | input | 1 | 异步置位；内部 2FF 同步释放 | N/A | 低有效复位。 |
| `awaddr` | input | 12 | `aclk` | N/A | 写地址，字节地址。 |
| `awprot` | input | 3 | `aclk` | N/A | 写保护属性，忽略；lint sink。 |
| `awvalid` | input | 1 | `aclk` | N/A | 写地址有效。 |
| `awready` | output | 1 | `aclk` | `0` | 写地址就绪；内部复位期间为 0，释放后空闲为 1。 |
| `wdata` | input | 32 | `aclk` | N/A | 写数据。 |
| `wstrb` | input | 4 | `aclk` | N/A | 写字节选通。 |
| `wvalid` | input | 1 | `aclk` | N/A | 写数据有效。 |
| `wready` | output | 1 | `aclk` | `0` | 写数据就绪；内部复位期间为 0，释放后空闲为 1。 |
| `bresp` | output | 2 | `aclk` | `2'b00` | 写响应；仅 `bvalid=1` 时有效；T+2 输出。 |
| `bvalid` | output | 1 | `aclk` | `0` | 写响应有效；T+2 置 1，保持到 `bready`。 |
| `bready` | input | 1 | `aclk` | N/A | 写响应就绪。 |
| `araddr` | input | 12 | `aclk` | N/A | 读地址，字节地址。 |
| `arprot` | input | 3 | `aclk` | N/A | 读保护属性，忽略；lint sink。 |
| `arvalid` | input | 1 | `aclk` | N/A | 读地址有效。 |
| `arready` | output | 1 | `aclk` | `0` | 读地址就绪；内部复位期间为 0，释放后空闲为 1。 |
| `rdata` | output | 32 | `aclk` | `0x0000_0000` | 读数据；仅 `rvalid=1` 时有效；T+2 输出。 |
| `rresp` | output | 2 | `aclk` | `2'b00` | 读响应；仅 `rvalid=1` 时有效；T+2 输出。 |
| `rvalid` | output | 1 | `aclk` | `0` | 读响应有效；T+2 置 1，保持到 `rready`。 |
| `rready` | input | 1 | `aclk` | N/A | 读响应就绪。 |
| `irq_src_i` | input | 4 | 异步数据输入；2FF 到 `aclk` | N/A | 4 位 level-sensitive 中断源，高有效。 |
| `irq_o` | output | 1 | 组合，源自 `aclk` 状态 | `0` | `irq_o = rst_ni && \|(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])`。 |

顶层参数：`ADDR_W=12`、`DATA_W=32`、`STRB_W=4`。G1 端口宽度固定为这些默认值；
参数只用于复用，不改变本任务的接口契约。

### 5.2 `axi_lite_slave` 端口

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

| 信号 | 方向 | 位宽 | 语义 |
|---|---|---:|---|
| `rst_ni` | input | 1 | 内部复位，低有效；异步置位、同步释放。 |
| `awprot` / `arprot` | input | 3 | 忽略；只进入模块内 lint sink，不参与任何逻辑。 |
| `wr_valid` | output | 1 | 同周期写请求；恰在 AW/W 较晚握手沿 T 为 1。 |
| `wr_addr` | output | 12 | 本次写地址：`aw_pending_q ? awaddr_q : awaddr`。 |
| `wr_data` | output | 32 | 本次写数据：`w_pending_q ? wdata_q : wdata`。 |
| `wr_strb` | output | 4 | 本次写字节选通：`w_pending_q ? wstrb_q : wstrb`。 |
| `wr_ready` | input | 1 | `reg_block` 接受写；本设计恒为 `rst_ni`。 |
| `wr_resp` | input | 2 | 本次写的组合响应；在 `wr_valid` 同周期有效。 |
| `rd_valid` | output | 1 | 读数据 sample 有效；在 AR 握手后的 T+1 为 1（`rvalid_s1_q`）。 |
| `rd_addr` | output | 12 | 本次读地址，等于 T 捕获的 `araddr_q`。 |
| `rd_ready` | input | 1 | `reg_block` 接受读；本设计恒为 `rst_ni`；slave 内做 lint sink，不参与 `rd_valid`/数据路径。 |
| `rd_data` | input | 32 | T+1 的组合读数据；由 `rd_addr` 和当前寄存器状态产生。 |
| `rd_resp` | input | 2 | T+1 的组合读响应；映射读 `OKAY`，错误读 `DECERR`。 |

### 5.3 `reg_block` 端口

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

| 信号 | 方向 | 位宽 | 语义 |
|---|---|---:|---|
| `wr_valid` | input | 1 | 同周期写请求（T）。 |
| `wr_addr` / `wr_data` / `wr_strb` | input | 12 / 32 / 4 | 写请求载荷；在 `wr_valid` 同周期稳定。 |
| `wr_ready` | output | 1 | 恒为 `rst_ni`；无等待状态。 |
| `wr_resp` | output | 2 | 组合写响应；由 `wr_addr` 的解码决定，与 `wr_valid` 无关。 |
| `rd_valid` | input | 1 | 读数据 sample 有效（T+1，`rvalid_s1_q`）；保留用于接口对称和断言，不参与 `rd_data`/`rd_resp` 生成。 |
| `rd_addr` | input | 12 | 读地址（T 捕获的 `araddr_q`）。 |
| `rd_ready` | output | 1 | 恒为 `rst_ni`。 |
| `rd_data` | output | 32 | 组合读数据；只依赖 `rd_addr` 和当前寄存器状态。 |
| `rd_resp` | output | 2 | 组合读响应；映射读 `OKAY`，否则 `DECERR`。 |
| `irq_sync_i` | input | 4 | `sync2_ff` 的 `ff2` 输出，已同步到 `aclk`。 |
| `irq_o` | output | 1 | 组合中断输出。 |

`rd_valid` 的 lint 处理：在 `reg_block` 内用 `logic unused_rd_valid; assign
unused_rd_valid = rd_valid;` sink，或在该端口上加 `/* verilator lint_off
UNUSEDSIGNAL */`。该 sink 不得进入 `rd_data`/`rd_resp`。读 mux 始终由
`rd_addr=araddr_q` 驱动，`rd_valid` 不参与数据选择。

### 5.4 `sync2_ff` 接口与契约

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

| 项目 | 契约 |
|---|---|
| 结构 | 两级触发器 `ff1_q -> ff2_q`；`q_o = ff2_q`。 |
| 复位 | `rst_ni=0` 时两级异步清 0；`rst_ni` 释放由 `reset_sync` 同步。 |
| 组合逻辑 | 两级之间、`d_i` 到 `ff1_q` 的 D 端、`ff2_q` 到 `q_o` 都不得插入组合逻辑。 |
| 延迟 | `d_i` 在 `clk_i` 沿被 `ff1_q` 采样；`q_o` 在第二个 `clk_i` 沿后反映 `d_i`。 |
| 属性 | 两级触发器加 `(* ASYNC_REG = "TRUE" *)`；工具不支持时忽略，不影响功能。 |
| 用途 | 本任务只实例化一次：`WIDTH=4`、`d_i=irq_src_i`、`q_o=irq_sync`。 |
| 不做 | 不做边沿检测、arming、复位同步；这些在 `reg_block` / `reset_sync`。 |

### 5.5 `reset_sync` 接口与契约

```systemverilog
module reset_sync (
  input  logic clk_i,
  input  logic arst_ni,
  output logic rst_ni
);
```

| 项目 | 契约 |
|---|---|
| 结构 | 两级触发器，D 端接 `1'b1`，两级都由 `arst_ni` 异步清 0；`rst_ni = q2_q`。 |
| 异步置位 | `arst_ni=0` 时 `rst_ni` 异步为 0；不要求 `clk_i` 翻转。 |
| 同步释放 | `arst_ni=1` 后第 1 个 `clk_i` 沿 `q1_q=1`；第 2 个沿 `q2_q=1`，`rst_ni=1`。 |
| 组合逻辑 | 两级之间不得插入组合逻辑；`rst_ni` 只由 `q2_q` 驱动。 |
| 用途 | top 唯一复位源；`rst_ni` 扇出到 `u_axi_slave`、`u_reg_block`、`u_irq_sync`。 |
| 不做 | 不用 `rst_ni` 复位自己（无组合环）；不产生其他复位。 |

### 5.6 内部请求与 2-cycle 流水线契约（关键）

写请求仍在 T（AW/W 较晚握手沿）同周期；读请求延后到 T+1；B/R 输出在 T+2。

组合方程（`axi_lite_slave` 内）：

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

wr_valid = rst_ni & aw_present & w_present & ~wr_busy_q & wr_ready
wr_addr  = aw_pending_q ? awaddr_q : awaddr
wr_data  = w_pending_q  ? wdata_q  : wdata
wr_strb  = w_pending_q  ? wstrb_q  : wstrb

rd_valid = rvalid_s1_q
rd_addr  = araddr_q
rdata_s1 = rd_data          // T+1 stage-1 combinational sample, not a flop
rresp_s1 = rd_resp          // T+1 stage-1 combinational sample, not a flop
```

`wr_valid` 中的 `~wr_busy_q` 在合法状态与 `awready`/`wready` gating 等价；它额外
防止非法 busy+pending 状态下误发第二笔写。

`rd_ready` 恒为 `rst_ni`；它不参与 `rvalid_s1_q`/`rdata_s1` 生成，以免在 ready
不为 1 时丢掉已经采样的读。`axi_lite_slave` 内用 `unused_rd_ready` sink 消费该
输入；`reg_block` 的 `rd_valid` 同样只做 lint sink。

**READY pending 选择：** 任务摘要用 `~aw_pending & ~w_pending` 简写；实现必须按
每通道解释：`awready` 只看 `aw_pending_q`，`wready` 只看 `w_pending_q`。如果两者
都抑制两个 pending，AW-first/W-first 会被锁死，违反 `F-016`；S2 §8.7 的逐通道
方程是本设计的权威。

时序方程（`axi_lite_slave` 内，异步复位 `rst_ni`）：

```text
// pending 捕获/消费（T）
aw_pending_q <= (aw_pending_q | aw_hs) & ~wr_valid
w_pending_q  <= (w_pending_q  | w_hs)  & ~wr_valid

if (aw_hs & ~wr_valid) awaddr_q <= awaddr
if (w_hs  & ~wr_valid) begin
  wdata_q <= wdata
  wstrb_q <= wstrb
end

// 写 T：side effect 同沿；stage-1 采样 wr_resp；busy 覆盖到 B 握手
if (wr_valid) bresp_d1_q <= wr_resp
bvalid_d1_q <= wr_valid
wr_busy_q   <= wr_valid | (wr_busy_q & ~b_hs)

// 读 T：捕获地址；rvalid_s1_q 是 one-cycle pulse；busy 覆盖到 R 握手
if (ar_hs) araddr_q <= araddr
rvalid_s1_q <= ar_hs
rd_busy_q   <= ar_hs | (rd_busy_q & ~r_hs)

// T+1：explicit output stage（禁止 alias）
if (bvalid_d1_q) begin
  bresp_q  <= bresp_d1_q
  bvalid_q <= bvalid_d1_q
end else if (b_hs) begin
  bvalid_q <= 1'b0
end

if (rvalid_s1_q) begin
  rdata_q  <= rdata_s1
  rresp_q  <= rresp_s1
  rvalid_q <= rvalid_s1_q
end else if (r_hs) begin
  rvalid_q <= 1'b0
end
```

**one-cycle pulse 语义：**

- `bvalid_d1_q <= wr_valid` 每个时钟都赋值，因此它只在 T+1 周期为 1；T+1 沿
  自动清 0，**不保持**。
- `rvalid_s1_q <= ar_hs` 每个时钟都赋值，因此它只在 T+1 周期为 1；T+1 沿自动
  清 0，**不保持**。
- 若把 `bvalid_d1_q`/`rvalid_s1_q` 保持到 T+2，output stage 会在 T+2 沿再次
  装载，导致 BVALID/RVALID 在 T+3 重新拉高/延伸。
- **禁止 alias：** `bvalid` 只能来自 `bvalid_q`，`rvalid` 只能来自 `rvalid_q`；
  `bvalid_d1_q`/`rvalid_s1_q` 是内部 stage-1，不得直接接到顶层输出。`rd_valid`
  是 `rvalid_s1_q`，不是 `rvalid`。

**B/R 输出级：**

- T+1 沿：`bvalid_d1_q=1` → `bresp_q<=bresp_d1_q`、`bvalid_q<=1`；`rvalid_s1_q=1`
  → `rdata_q<=rdata_s1`、`rresp_q<=rresp_s1`、`rvalid_q<=1`。
- T+2：`bvalid=1`/`rvalid=1`，载荷稳定；B/R 握手后清除 `bvalid_q`/`rvalid_q`。
- T+3：`bvalid=0`/`rvalid=0`，`wr_busy_q`/`rd_busy_q` 已清 0，READY 回 1。

**busy 覆盖：**

- `wr_busy_q` 从 T 覆盖到 B 握手；`awready/wready` 在 T+1、T+2 为 0，下一请求
  不早于 T+3。
- `rd_busy_q` 从 T 覆盖到 R 握手；`arready` 在 T+1、T+2 为 0，下一请求不早于 T+3。
- 若 B/R 被反压，busy 保持，下一请求顺延；不是死锁。

**无组合环论证：**

- `wr_valid` 依赖 `aw_present`/`w_present`，后者依赖 `aw_hs`/`w_hs`，后者依赖
  `awready`/`wready`，后者只依赖 `rst_ni`、`aw_pending_q`、`w_pending_q`、
  `wr_busy_q`；不依赖 `wr_valid` 或 `wr_ready`。
- `wr_ready`/`rd_ready` 由 `reg_block` 恒驱动 `rst_ni`，不是 `wr_valid` 的函数。
- `rdata_s1`/`rresp_s1` 只由 `reg_block` 的读 mux 驱动；读 mux 只依赖
  `rd_addr=araddr_q` 和当前寄存器状态，不依赖 `wr_valid`/`wr_data`/`wr_strb`。
- 任何握手发生时 `rst_ni=1`，所以 `wr_ready`/`rd_ready` 必为 1；不会出现
  “握手被接受但内部请求未发出”的丢请求。S4/S6 用 `A-AXI-10` 检查
  `ar_hs |-> rd_ready` 与 `(aw_hs || w_hs) |-> wr_ready`。

### 5.7 流水线寄存器映射

| 寄存器/信号 | 位宽 | 更新/采样 | 复位 | 角色 |
|---|---:|---|---:|---|
| `aw_pending_q` | 1 | T 捕获/消费 | 0 | AW 已握手、未被写消费 |
| `w_pending_q` | 1 | T 捕获/消费 | 0 | W 已握手、未被写消费 |
| `awaddr_q` | 12 | AW 握手且未 fire | 0 | T 捕获的写地址 |
| `wdata_q` / `wstrb_q` | 32 / 4 | W 握手且未 fire | 0 | T 捕获的写数据/选通 |
| `wr_busy_q` | 1 | T 置 1；B 握手清 0 | 0 | 写通道 T→B 覆盖 |
| `bresp_d1_q` | 2 | T 采样 `wr_resp` | 0 | 写 stage-1 响应 |
| `bvalid_d1_q` | 1 | `<= wr_valid`；T+1 清 0 | 0 | 写 one-cycle pulse |
| `bresp_q` / `bvalid_q` | 2 / 1 | T+1 沿装载；B 握手清 `bvalid_q` | 0 | 写 output stage |
| `rd_busy_q` | 1 | T 置 1；R 握手清 0 | 0 | 读通道 T→R 覆盖 |
| `araddr_q` | 12 | AR 握手 T 捕获 | 0 | T+1 读 mux 地址 |
| `rvalid_s1_q` | 1 | `<= ar_hs`；T+1 清 0 | 0 | 读 one-cycle pulse |
| `rdata_s1` / `rresp_s1` | 32 / 2 | T+1 组合 sample `rd_data`/`rd_resp` | N/A（组合） | 读 stage-1 sample |
| `rdata_q` / `rresp_q` / `rvalid_q` | 32 / 2 / 1 | T+1 沿装载；R 握手清 `rvalid_q` | 0 | 读 output stage |

- 新增 stage-1/control FF：`araddr_q` 12 + `rvalid_s1_q` 1 + `rd_busy_q` 1 +
  `bresp_d1_q` 2 + `bvalid_d1_q` 1 + `wr_busy_q` 1 = 18 FF。
- `rdata_s1`/`rresp_s1` 是组合 sample，不是 flop，不计 FF。
- output-stage 38 FF（`rdata_q` 32 + `rresp_q` 2 + `rvalid_q` 1 + `bresp_q` 2 +
  `bvalid_q` 1）是既有 B/R 输出寄存器，已含在 S2 的 181 基线中。

---

## 6. 数据通路与控制

### 6.1 写通路（T → T+1 → T+2）

1. AW 和 W 可任意顺序到达。`axi_lite_slave` 用 `aw_pending_q`/`w_pending_q`
   各捕获 1 个请求；捕获后对应 READY 变 0，保证同通道 1 outstanding。
2. 当两个通道都 present（已捕获或本拍握手）且 `wr_busy_q=0` 时，`wr_valid=1`；
   `wr_addr`/`wr_data`/`wr_strb` 组合选择捕获值或本拍输入。
3. **T 沿：** `reg_block` 应用写副作用；`wr_resp` 同周期组合有效；
   `axi_lite_slave` 把 `wr_resp` 采进 `bresp_d1_q`、置 `bvalid_d1_q=1`、
   `wr_busy_q=1`。
4. **T+1：** `bvalid_d1_q=1`、`bvalid=0`、`bresp=old`；`wr_busy_q=1`；
   `awready=wready=0`。T+1 沿 output stage 装载 `bresp_q<=bresp_d1_q`、
   `bvalid_q<=bvalid_d1_q`；`bvalid_d1_q` 清 0。
5. **T+2：** `bvalid=1`、`bresp` 稳定；若 `bready=1`，B 握手，`bvalid_q` 清 0；
   `wr_busy_q` 清 0。
6. **T+3：** `bvalid=0`、`wr_busy_q=0`、`awready=wready=1`；可接受下一笔写。

### 6.2 读通路（T → T+1 → T+2）

1. `arready = rst_ni & ~rd_busy_q`；AR 握手 T：`araddr_q<=araddr`、
   `rd_busy_q<=1`、`rvalid_s1_q<=1`。
2. **T+1：** `rd_valid=rvalid_s1_q=1`、`rd_addr=araddr_q`；`reg_block` 从
   `rd_addr` 和当前寄存器状态组合产生 `rd_data`/`rd_resp`；`rdata_s1=rd_data`、
   `rresp_s1=rd_resp` 是 T+1 stage-1 组合 sample。T+1 沿 output stage 装载
   `rdata_q<=rdata_s1`、`rresp_q<=rresp_s1`、`rvalid_q<=rvalid_s1_q`；
   `rvalid_s1_q` 清 0。`rvalid` 仍为 0。
3. **T+2：** `rvalid=1`、`rdata`/`rresp` 稳定；若 `rready=1`，R 握手，
   `rvalid_q` 清 0；`rd_busy_q` 清 0。
4. **T+3：** `rvalid=0`、`rd_busy_q=0`、`arready=1`；可接受下一笔读。

### 6.3 地址解码与响应

`reg_block` 内对写、读地址各做一份独立解码，避免共享中间信号：

```text
wr_word   = wr_addr[4:2]
wr_mapped = (wr_addr[11:5] == 7'b0) && (wr_addr[1:0] == 2'b00)
wr_ro     = (wr_word == 3'd0) || (wr_word == 3'd3) || (wr_word == 3'd7)

wr_resp = !wr_mapped ? DECERR : wr_ro ? SLVERR : OKAY

rd_word   = rd_addr[4:2]
rd_mapped = (rd_addr[11:5] == 7'b0) && (rd_addr[1:0] == 2'b00)
rd_resp   = rd_mapped ? OKAY : DECERR
rd_data   = rd_mapped ? rd_mux(rd_word) : 32'd0
```

解码覆盖：

| 地址 | `word` | 访问 | 写响应 | 读响应 |
|---|---:|---|---|---|
| `0x000` | 0 | `ID` RO | `SLVERR` | `OKAY`，`0x4158_494C` |
| `0x004` | 1 | `SCRATCH` RW | `OKAY` | `OKAY`，当前值 |
| `0x008` | 2 | `CTRL` RW | `OKAY` | `OKAY`，`{31'b0, ENABLE}` |
| `0x00C` | 3 | `STATUS` RO | `SLVERR` | `OKAY`，`{30'b0, irq_o, ENABLE}` |
| `0x010` | 4 | `IRQ_STATUS` W1C | `OKAY` | `OKAY`，`{28'b0, IRQ_STATUS}` |
| `0x014` | 5 | `IRQ_ENABLE` RW | `OKAY` | `OKAY`，`{28'b0, IRQ_ENABLE}` |
| `0x018` | 6 | `SCRATCH2` RW | `OKAY` | `OKAY`，当前值 |
| `0x01C` | 7 | `VERSION` RO | `SLVERR` | `OKAY`，`0x0001_0000` |
| 其他对齐地址 | — | 未映射 | `DECERR` | `DECERR`，`0` |
| 非对齐地址 | — | 未映射 | `DECERR` | `DECERR`，`0` |

- 地址错误优先于 RO 写错误：`!wr_mapped` 先判 `DECERR`，再判 `wr_ro` 的
  `SLVERR`。
- `rresp` 不产生 `SLVERR`；读错误只有 `DECERR`。
- 任何错误都没有寄存器副作用。
- 写响应在 T 采样到 `bresp_d1_q`；读响应在 T+1 采样到 `rresp_s1`。

### 6.4 写副作用

`wr_ok = wr_valid & wr_ready & wr_mapped & ~wr_ro`。在本设计中 `wr_ready=rst_ni`，
所以 `wr_ok` 等价于 `wr_valid & rst_ni & wr_mapped & ~wr_ro`。副作用在 T 沿发生。

| 寄存器 | 条件 | 更新 |
|---|---|---|
| `SCRATCH` | `wr_ok && word==1` | 按 `wr_strb` 逐字节合并 `wr_data` |
| `CTRL.ENABLE` | `wr_ok && word==2 && wr_strb[0]` | `ctrl_enable_q <= wr_data[0]` |
| `IRQ_STATUS` | `wr_ok && word==4 && wr_strb[0]` | W1C set-priority：`irq_status_q <= (irq_status_q & ~irq_clear) \| irq_rising`；该条件下 `irq_clear=wr_data[3:0]`，`irq_rising` 含 `armed_q`；set=1、clear=1 时 next=1。 |
| `IRQ_ENABLE` | `wr_ok && word==5 && wr_strb[0]` | `irq_enable_q <= wr_data[3:0]` |
| `SCRATCH2` | `wr_ok && word==6` | 按 `wr_strb` 逐字节合并 `wr_data` |

`CTRL[31:1]`、`IRQ_ENABLE[31:4]`、`IRQ_STATUS[31:4]` 是保留位；不存储，读为 0，
写忽略。`ID`/`STATUS`/`VERSION` 是 RO；`wr_ok` 为 0。

字节合并函数（`reg_block` 内）：

```systemverilog
function automatic logic [DATA_W-1:0] merge_bytes(
  input logic [DATA_W-1:0] old_v,
  input logic [DATA_W-1:0] new_v,
  input logic [STRB_W-1:0] strb
);
  logic [DATA_W-1:0] merged;
  for (int b = 0; b < STRB_W; b++) begin
    merged[8*b +: 8] = strb[b] ? new_v[8*b +: 8] : old_v[8*b +: 8];
  end
  return merged;
endfunction
```

### 6.5 读 mux

`rd_data_mux` 只依赖 `rd_word` 和当前寄存器状态：

```text
3'd0: 32'h4158_494C                       // ID
3'd1: scratch_q                            // SCRATCH
3'd2: {31'b0, ctrl_enable_q}               // CTRL
3'd3: {30'b0, irq_o, ctrl_enable_q}        // STATUS
3'd4: {28'b0, irq_status_q}                // IRQ_STATUS
3'd5: {28'b0, irq_enable_q}                // IRQ_ENABLE
3'd6: scratch2_q                           // SCRATCH2
3'd7: 32'h0001_0000                        // VERSION
default: 32'd0
```

`rd_data = rd_mapped ? rd_data_mux : 32'd0`。`rd_data` 不引用 `wr_valid`、
`wr_data`、`wr_strb`、`rd_valid` 或 `wr_resp`。T+1 的 `rdata_s1` 直接取
`rd_data`，在 T+1 沿被 output stage 采样。

---

## 7. 状态与标志摘要

完整的转移表、同周期优先级和非法状态恢复在 `fsm.md`；本节只列出实现所需的
状态和复位值。

### 7.1 写通道状态/标志

| 标志 | 位宽 | 复位 | 含义 |
|---|---:|---:|---|
| `aw_pending_q` | 1 | 0 | AW 已握手但尚未被写事务消费 |
| `w_pending_q` | 1 | 0 | W 已握手但尚未被写事务消费 |
| `wr_busy_q` | 1 | 0 | 写通道从 T 到 B 握手忙 |
| `awaddr_q` | 12 | 0 | 捕获的 AW 地址（AW 先到时使用） |
| `wdata_q` | 32 | 0 | 捕获的 W 数据（W 先到时使用） |
| `wstrb_q` | 4 | 0 | 捕获的 W 字节选通 |
| `bresp_d1_q` | 2 | `2'b00` | stage-1 写响应；W_B_DELAY 时有效 |
| `bvalid_d1_q` | 1 | 0 | one-cycle pulse；T+1 为 1，T+1 沿清 0 |
| `bresp_q` | 2 | `2'b00` | output-stage 写响应；`bvalid_q=1` 时有效 |
| `bvalid_q` | 1 | 0 | output-stage BVALID；T+2 为 1，保持到 B 握手 |

等价状态：`W_IDLE`、`W_AW_PENDING`、`W_W_PENDING`、`W_B_DELAY`（T+1）、
`W_B_PENDING`（T+2）；非法组合见 `fsm.md` §7。

### 7.2 读通道状态/标志

| 标志 | 位宽 | 复位 | 含义 |
|---|---:|---:|---|
| `rd_busy_q` | 1 | 0 | 读通道从 T 到 R 握手忙 |
| `araddr_q` | 12 | 0 | T 捕获的读地址；T+1 送 `rd_addr` |
| `rvalid_s1_q` | 1 | 0 | one-cycle pulse；T+1 为 1，T+1 沿清 0；`rd_valid` |
| `rdata_q` | 32 | 0 | output-stage 读数据 |
| `rresp_q` | 2 | `2'b00` | output-stage 读响应 |
| `rvalid_q` | 1 | 0 | output-stage RVALID；T+2 为 1，保持到 R 握手 |

等价状态：`R_IDLE`、`R_SAMPLE`（T+1）、`R_PENDING`（T+2）。

### 7.3 `reg_block` 状态

| 状态 | 位宽 | 复位 | 说明 |
|---|---:|---:|---|
| `scratch_q` | 32 | 0 | `SCRATCH` |
| `scratch2_q` | 32 | 0 | `SCRATCH2` |
| `ctrl_enable_q` | 1 | 0 | `CTRL.ENABLE` |
| `irq_enable_q` | 4 | 0 | `IRQ_ENABLE[3:0]` |
| `irq_status_q` | 4 | 0 | 粘滞 `IRQ_STATUS[3:0]` |
| `ff2_q` | 4 | 0 | `irq_sync_i` 的上一拍，用于 0→1 边沿检测 |
| `armed_q` | 4 | 0 | 每 bit 的 arming 标志 |
| `arm_count_q` | 2 | 0 | 全局 2 拍 startup counter，饱和于 2 |

`ID`/`VERSION` 是常量；`STATUS` 是组合读值，不存储。

---

## 8. 错误路径

| 条件 | `bresp`/`rresp` | `rdata` | 副作用 |
|---|---|---|---|
| 映射读 | `OKAY` | 寄存器值 | 无 |
| 映射 RW/W1C 写 | `OKAY` | N/A | 按 `wstrb` 更新 |
| 映射 RO 写 | `SLVERR` | N/A | 无 |
| 非对齐读/写 | `DECERR` | 0 | 无 |
| 未映射对齐读/写 | `DECERR` | 0 | 无 |
| 全零 `wstrb` 写 RW/W1C | `OKAY` | N/A | 无 |
| 全零 `wstrb` 写 RO | `SLVERR` | N/A | 无 |

- 错误响应不改变 `IRQ_STATUS`、`IRQ_ENABLE` 或 `irq_o`。
- 错误响应不改变任何寄存器；`wr_ok` 包含 `wr_mapped & ~wr_ro`。
- `bresp`/`rresp` 从不驱动 `2'b01`。
- 错误只影响对应事务，不影响另一通道的并发事务。
- 写错误在 T 采样到 `bresp_d1_q`；读错误在 T+1 采样到 `rresp_s1`。

---

## 9. W1C 与 IRQ 路径

### 9.1 边沿检测与置位

- `irq_sync_i` 是 `sync2_ff` 的 `ff2` 输出，已同步到 `aclk`。
- `ff2_q` 是 `irq_sync_i` 的上一拍（文档中也称 `irq_sync_q`）；边沿检测只在
  `ff2_q` 上，不在 raw `irq_src_i` 或 `ff1` 上。
- `irq_rising[i] = irq_sync_i[i] & ~ff2_q[i] & armed_q[i]`。
- `irq_status_q` 更新（set-priority）：`irq_status_q <= (irq_status_q & ~irq_clear) | irq_rising`。
- `irq_clear` 只在 `wr_ok && word==4 && wr_strb[0]` 时为 `wr_data[3:0]`，否则为 0。
- 同一 bit 同沿 set 与 clear：先 AND ~clear 再 OR set，set 胜；**set=1、clear=1
  时 status next = 1**。注意：先 OR set 再 AND ~clear 是 clear-priority 顺序，
  会得到 clear-wins，违反 `F-039`，不得使用。
- 清除后源仍为高：`ff2_q` 已为 1，不再产生新的 0→1；不会自行重设。源必须先回
  低再高。

### 9.2 per-bit arming

`reg_block` 内两个状态：`arm_count_q[1:0]` 和 `armed_q[3:0]`。

```text
if (!rst_ni) begin
  arm_count_q <= 0
  armed_q     <= 0
end else begin
  ff2_q <= irq_sync_i

  if (arm_count_q < 2'd2) begin
    arm_count_q <= arm_count_q + 2'd1
  end else begin
    armed_q <= armed_q | ~irq_sync_i
  end
end
```

- 内部复位释放后，`arm_count_q` 从 0 开始；前两个 `aclk` 沿只递增，不 arming。
- 第三个 `aclk` 沿起，`arm_count_q==2`；每个 current `irq_sync_i[i]==0` 的 bit
  置 `armed_q[i]=1`。arming 使用 current `ff2`，不是 next-state 值。
- 某 bit 在第三个沿仍为高，则保持 unarmed；直到后续某个沿 current `ff2[i]==0`
  才置 armed。该 bit 不阻止其他 bit armed。
- `armed_q` 一旦置 1，在复位前保持 1。
- `irq_status_q` 的 set 使用 old `armed_q`（非阻塞赋值），所以 arming 沿本身不会
  产生 set；这也与 `model.py` 的调用顺序一致。

### 9.3 `irq_o`

```text
irq_o = rst_ni && |(irq_status_q & irq_enable_q)
```

- 组合输出，不是寄存器；没有毛刺过滤或额外同步。
- `IRQ_ENABLE[i]=0` 只屏蔽 `irq_o`；`IRQ_STATUS[i]` 仍可置位。
- `STATUS[1]` 使用当前 `irq_o`。
- 内部复位期间 `rst_ni=0`，`irq_o=0`；复位后 `irq_status_q=0`、`irq_enable_q=0`，
  未使能时也为 0。
- 更新 `IRQ_STATUS`/`IRQ_ENABLE` 的 `aclk` 沿之后，`irq_o` 立即反映新值。读事务
  AR 沿为 T，数据在 T+1 采样；T 的更新对 `STATUS` 读可见，T+1 的更新为
  pre-edge，对该读不可见（见第 10 节）。

### 9.4 W1C 清除路径

`irq_clear` 的完整条件：

```text
wr_ok    = wr_valid & wr_ready & wr_mapped & ~wr_ro
irq_clear = (wr_ok && (wr_word == 3'd4) && wr_strb[0]) ? wr_data[3:0] : 4'd0
```

- 状态更新式：`irq_status_q <= (irq_status_q & ~irq_clear) | irq_rising`。
  同一 bit set=1、clear=1 时 next=1（`F-039` set-wins）。
- 只有 byte lane 0 控制已实现位；`wstrb[3:1]` 对 `IRQ_STATUS` 无影响。
- `wdata[i]=1` 清除 bit i；`wdata[i]=0` 保持；W1C 不能置位。
- 读 `IRQ_STATUS` 不产生 `irq_clear`，无读副作用。
- `DECERR`/`SLVERR` 写不产生 `wr_ok`，不改变状态。

---

## 10. read-after-write at the AR edge

要求 `F-018`：AR 沿为 T，数据在 T+1 采样。T 的写副作用、W1C 清除或同步 IRQ
置位对 T 的读可见；T+1 的写副作用、W1C 清除或同步 IRQ 置位与数据采样同沿，
读返回 pre-edge 旧值。

论证：

1. `reg_block` 的读 mux 只依赖 `rd_addr=araddr_q` 和当前寄存器状态
   `scratch_q`、`scratch2_q`、`ctrl_enable_q`、`irq_status_q`、`irq_enable_q`、
   `irq_o`。它不引用 `wr_valid`、`wr_addr`、`wr_data`、`wr_strb`、`wr_resp`。
2. **T 的写：** 写副作用在 T 沿更新状态；T+1 读 mux 看到新状态，`rdata_s1`
   在 T+1 组合采样到新值，T+1 沿装入 `rdata_q`，T+2 输出。满足 read-after-write
   at the AR edge。
3. **T+1 的写：** T+1 是数据采样沿；该沿的写副作用在 T+1 沿之后才更新状态，
   `rdata_s1` 在 T+1 沿前仍为旧值，`rdata_q` 采到 pre-edge 旧值。
4. **同沿 W1C/IRQ set：** 在 T 更新对 T 的读可见；在 T+1 更新为 pre-edge，不改变
   该次读。
5. **`STATUS` 读：** `STATUS[0]` 用 T+1 采样的 `CTRL.ENABLE`；`STATUS[1]` 用
   T+1 采样的 `irq_o`。T 的 `CTRL`/`IRQ_ENABLE`/`IRQ_STATUS` 更新可见；T+1 的
   更新为 pre-edge。
6. `rd_valid` 不参与 `rd_data`/`rd_resp` 生成；`reg_block` 的读路径没有来自写
   请求的组合透传。

因此 read-after-write 是流水线结构保证，不依赖 TB 调用顺序。S4 应把它写成 formal
属性：`rd_data` 与 `wr_valid`/`wr_data`/`wr_strb` 无关；T 写对 T+1 采样可见；
T+1 写为 pre-edge。

---

## 11. Buffer / FIFO 尺寸

| Buffer | 深度 | 位宽 | 依据 |
|---|---:|---:|---|
| AW 捕获 `awaddr_q` + `aw_pending_q` | 1 | 12 + 1 | AW 可先于 W 到达；捕获后 `awready=0`，同通道不允许第二个 AW。 |
| W 捕获 `wdata_q` / `wstrb_q` + `w_pending_q` | 1 | 32 + 4 + 1 | W 可先于 AW 到达；捕获后 `wready=0`，同通道不允许第二个 W。 |
| B 响应流水线 | 2 级 | 2 + 1 per stage | T→T+1→T+2；只有 1 个写 outstanding；`bvalid` 保持到 `bready`。 |
| R 地址 `araddr_q` | 1 | 12 | AR T 捕获；T+1 读 mux 使用；R 完成前不能接受下一 AR。 |
| R 数据流水线 | 2 级 | 32 + 2 + 1 per stage | T+1 数据采样；T+2 输出；只有 1 个读 outstanding。 |
| `wr_busy_q` / `rd_busy_q` | 1 each | 1 + 1 | 覆盖 T 到 B/R 握手；保证下一请求不早于 T+3。 |

- 没有 FIFO、没有 skid buffer。原因：同通道 1 outstanding；`reg_block` 每周期
  都能接受请求（`wr_ready=rd_ready=rst_ni`）；2-stage 流水是固定延迟，不是排队。
  FIFO 不会提高吞吐（响应/流水是固定瓶颈），只会增加面积和延迟。
- AR 地址必须捕获：读数据在 T+1 从 `araddr_q` 采样；这是 read-after-write 的
  基础。AR 握手后 `arready=0`，直到 R 完成，主机的 `araddr` 不再被使用。
- 若未来支持多 outstanding/突发，必须增加 FIFO/skid buffer 并重新评估 S2。

---

## 12. 复位值表

| 状态/输出 | 复位值 | 复位类型 |
|---|---|---|
| `reset_sync.q1_q` / `q2_q` | 0 / 0 | 异步 `aresetn` 清 0 |
| `sync2_ff.ff1_q` / `ff2_q` | 0 / 0 | 异步 `rst_ni` 清 0 |
| `aw_pending_q` / `w_pending_q` | 0 / 0 | 异步 `rst_ni` |
| `wr_busy_q` / `rd_busy_q` | 0 / 0 | 异步 `rst_ni` |
| `awaddr_q` / `wdata_q` / `wstrb_q` | 0 / 0 / 0 | 异步 `rst_ni` |
| `bresp_d1_q` / `bvalid_d1_q` | `2'b00` / 0 | 异步 `rst_ni` |
| `bresp_q` / `bvalid_q` | `2'b00` / 0 | 异步 `rst_ni` |
| `araddr_q` / `rvalid_s1_q` | 0 / 0 | 异步 `rst_ni` |
| `rdata_q` / `rresp_q` / `rvalid_q` | 0 / `2'b00` / 0 | 异步 `rst_ni` |
| `rdata_s1` / `rresp_s1` | N/A | 组合 sample，不是 flop |
| `scratch_q` / `scratch2_q` | 0 / 0 | 异步 `rst_ni` |
| `ctrl_enable_q` / `irq_enable_q` | 0 / 0 | 异步 `rst_ni` |
| `irq_status_q` / `ff2_q` / `armed_q` | 0 / 0 / 0 | 异步 `rst_ni` |
| `arm_count_q` | 0 | 异步 `rst_ni` |
| `awready` / `wready` / `arready` | 0（内部复位期间） | 组合 gating `rst_ni` |
| `bvalid` / `rvalid` | 0 | output-stage 寄存器复位 |
| `bresp` / `rresp` / `rdata` | `2'b00` / `2'b00` / 0 | output-stage 寄存器复位 |
| `irq_o` | 0（内部复位期间） | 组合 gating `rst_ni` |

---

## 13. 需求追踪矩阵

下表把每条 `F-xxx` 映射到至少一个模块和一个验证钩子。钩子的信号/断言定义见
`coding_plan.md` §5。没有 orphan 需求。

| 需求 | 模块 | 验证钩子 | 说明 |
|---|---|---|---|
| `F-001` | top、`axi_lite_slave` | `VH-TOP-01` | 端口集合/位宽/方向与 G1 完全一致；lint/结构检查。 |
| `F-002` | top、`reset_sync`、`sync2_ff`、所有时序块 | `VH-TOP-01`、`VH-CDC-01` | 只有 `aclk`；所有状态在 `posedge aclk` 更新。 |
| `F-003` | `reset_sync` | `VH-RST-01` | `aresetn=0` 不要求 `aclk` 即异步拉低 `rst_ni`；释放恰好 2 个 `aclk` 沿；`aresetn` 只进 `u_reset_sync`。 |
| `F-004` | `reg_block` | `VH-REG-02`、`VH-RST-01` | 复位值逐寄存器检查。 |
| `F-005` | `axi_lite_slave`、`reg_block` | `VH-AXI-05` | 内部复位期间 READY/VALID/载荷/`irq_o` 全 0；流水线寄存器清 0。 |
| `F-006` | `axi_lite_slave`、`reg_block`、`reset_sync` | `VH-AXI-05` | 事务中复位：无 B/R，状态/流水线丢弃，重试成功。 |
| `F-007` | `axi_lite_slave` | `VH-AXI-05` | 释放后空闲 READY=1；无未请求/陈旧响应。 |
| `F-008` | top、`axi_lite_slave` | `VH-PROT-01`、`VH-TOP-01` | `awprot`/`arprot` 各 8 值 × 读/写 × mapped/RO/unmapped 扫描；响应/数据/状态不变；结构上 `unused_prot` 是唯一消费者。 |
| `F-009` | top、`reset_sync`、`sync2_ff` | `VH-CDC-01` | 只允许两条 2FF CDC；结构检查。 |
| `F-010` | `axi_lite_slave` | `VH-AXI-01`、`VH-AXI-02` | READY 不依赖 VALID；复位窗口；busy gating。 |
| `F-011` | `axi_lite_slave` | `VH-AXI-03` | BVALID 不依赖 BREADY；BRESP 稳定。 |
| `F-012` | `axi_lite_slave` | `VH-AXI-03` | RVALID 不依赖 RREADY；RDATA/RRESP 稳定。 |
| `F-013` | `axi_lite_slave` | `VH-AXI-03`、`VH-AXI-06` | B 仅在 AW+W 后且 T+2；R 仅在 AR 后且 T+2。 |
| `F-014` | `axi_lite_slave` | `VH-AXI-03` | 每请求恰好一个 B/R；无重复/无请求响应。 |
| `F-015` | `axi_lite_slave` | `VH-AXI-01`、`VH-AXI-02`、`VH-AXI-09` | 同通道 1 outstanding；busy 覆盖 T→握手；下次 T+3。 |
| `F-016` | `axi_lite_slave` | `VH-AXI-04` | AW/W 任意顺序；读写并发；B/R 无顺序。 |
| `F-017` | `axi_lite_slave`、`reg_block` | `VH-AXI-06`、`VH-AXI-07` | 写副作用 T、`bvalid` T+2；读地址 T、数据 T+1、`rvalid` T+2；无额外等待。 |
| `F-018` | `reg_block`、`axi_lite_slave` | `VH-AXI-08`、`VH-REG-05` | T 写对 T+1 采样可见；T+1 写为 pre-edge；W1C/IRQ set 同理。 |
| `F-019` | `axi_lite_slave` | `VH-AXI-03` | 载荷仅在 VALID=1 时检查。 |
| `F-020` | `reg_block` | `VH-REG-01` | 8 个偏移映射；无别名。 |
| `F-021` | `reg_block` | `VH-REG-01` | 非对齐 DECERR；读 0；无副作用。 |
| `F-022` | `reg_block` | `VH-REG-01` | 未映射 DECERR；读 0；无副作用。 |
| `F-023` | `reg_block` | `VH-REG-01` | RO 写 SLVERR；值不变。 |
| `F-024` | `reg_block` | `VH-REG-01`、`VH-REG-03`、`VH-REG-04` | RW/W1C 写 OKAY 和副作用。 |
| `F-025` | `reg_block` | `VH-REG-01`、`VH-REG-02` | 映射读 OKAY 和数据。 |
| `F-026` | `reg_block` | `VH-REG-01` | 编码 OKAY/SLVERR/DECERR；不驱动 2'b01。 |
| `F-027` | `reg_block` | `VH-REG-01` | 地址错误优先于 RO SLVERR。 |
| `F-028` | `reg_block` | `VH-REG-02` | `ID=0x4158_494C`；写 SLVERR。 |
| `F-029` | `reg_block` | `VH-REG-02` | `VERSION=0x0001_0000`；写 SLVERR。 |
| `F-030` | `reg_block` | `VH-REG-03` | SCRATCH/SCRATCH2 读写和字节选通。 |
| `F-031` | `reg_block` | `VH-REG-03` | CTRL.ENABLE lane 0；保留位读 0。 |
| `F-032` | `reg_block` | `VH-REG-02` | STATUS[0]=ENABLE，STATUS[1]=irq_o，高位 0。 |
| `F-033` | `reg_block` | `VH-REG-02`、`VH-REG-04` | IRQ_STATUS 4 位粘滞；高位 0；读不清除。 |
| `F-034` | `reg_block` | `VH-REG-03` | IRQ_ENABLE lane 0；高位 0。 |
| `F-035` | `reg_block` | `VH-REG-05` | 读无副作用。 |
| `F-036` | `reg_block` | `VH-REG-03` | 16 种 wstrb 的字节合并。 |
| `F-037` | `reg_block` | `VH-REG-03` | CTRL/IRQ_STATUS/IRQ_ENABLE 只有 lane 0 有效。 |
| `F-038` | `reg_block` | `VH-REG-04` | W1C 只清不置；lane 0；写 0 保持。 |
| `F-039` | `reg_block` | `VH-REG-04` | 同沿同步 set 优先于 W1C clear。 |
| `F-040` | `reg_block` | `VH-EN-01`、`VH-IRQ-03` | `CTRL.ENABLE=0` 和 `=1` 下分别执行寄存器访问、W1C、IRQ set/clear；行为一致，只有 `STATUS[0]` 随 ENABLE 变化。 |
| `F-041` | `reg_block`、`sync2_ff` | `VH-IRQ-01` | 同步后 0→1 置位；粘滞。 |
| `F-042` | `reg_block` | `VH-IRQ-03` | 清除后源高不重设；先低后高。 |
| `F-043` | `reg_block` | `VH-IRQ-03` | `irq_o` 组合公式；非寄存器。 |
| `F-044` | `reg_block` | `VH-IRQ-03`、`VH-AXI-08` | 沿后立即更新；`STATUS` 数据 T+1 采样，T 更新可见，T+1 pre-edge；屏蔽不驱动。 |
| `F-045` | `sync2_ff`、top | `VH-IRQ-01`、`VH-CDC-01` | 2FF 结构；不旁路；不在 raw/ff1 上检测。 |
| `F-046` | `axi_lite_slave` | `VH-AXI-03`、`VH-AXI-06` | 无提前/重复响应；阻塞时载荷稳定；T+2 之前无 B/R。 |
| `F-047` | `reg_block` | `VH-ERR-01`、`VH-REG-05` | 对 DECERR/SLVERR 读/写做前后状态快照（所有寄存器、IRQ_STATUS/IRQ_ENABLE/irq_o）；快照必须一致，证明无副作用。 |
| `F-048` | `reg_block` | `VH-REG-04`、`VH-IRQ-03` | W1C 不能置位；读不清除；屏蔽不驱动。 |
| `F-049` | `reg_block` | `VH-REG-01` | 不别名；映射外不返回 OKAY。 |
| `F-050` | top、`reg_block` | `VH-TOP-01`、`VH-CDC-01` | 只 `aclk`；无额外 CDC；ENABLE 不门控。 |
| `F-051` | `reg_block`、`sync2_ff` | `VH-IRQ-01` | `ff2` 与 `ff2_q` 边沿检测；2FF 延迟。 |
| `F-052` | `reset_sync`、`axi_lite_slave` | `VH-RST-01`、`VH-AXI-05` | 2FF 复位释放；READY 窗口；流水线复位。 |
| `F-053` | `reg_block` | `VH-IRQ-02` | per-bit arming；第三个沿；高穿复位只阻止该 bit。 |
| `F-054` | `reg_block` | `VH-IRQ-03` | 屏蔽状态仍置位；只有 irq_o 被屏蔽。 |
| `F-055` | `axi_lite_slave` | `VH-AXI-07`、`VH-AXI-06` | 读流水：AR T→`araddr_q`；`rvalid_s1_q` T+1；`rdata_q`/`rresp_q`/`rvalid_q` T+1 装载；RVALID T+2；复位清。 |
| `F-056` | `axi_lite_slave` | `VH-AXI-07`、`VH-AXI-06` | 写流水：T 副作用；`bvalid_d1_q` T+1；`bvalid_q` T+2；复位清。 |
| `F-057` | `axi_lite_slave` | `VH-AXI-09` | 每通道约 3 cycles/事务；0.333/0.667；T+3 下一请求；1W+1R；无额外等待。 |

Orphan 检查：`F-001`…`F-057` 全部有模块和钩子；无 orphan。

---

## 14. 未决问题、假设与残余风险

### 14.1 未决问题

无。S3 的所有实现选择都在 G1/S2 冻结边界内，已记录在 `grill.md`；manifest 的
`open_questions` 为空。

### 14.2 关键假设

- 主机合规（S1 A1）：VALID/载荷稳定，复位期间不驱动 VALID。
- `reg_block` 的 `wr_ready`/`rd_ready` 恒为 `rst_ni`；若未来引入内部等待，必须
  增加 skid buffer 并回到 S2。
- `irq_src_i` 是异步 level 输入；2FF + `ff2_q` 边沿检测是唯一的 IRQ 同步路径。
- 固定 2-cycle 流水：写 T→T+1→T+2；读 T 地址→T+1 数据→T+2 输出。
- 不设硬频率目标；`timing.md` 的 100 MHz 只是示意；S2 面积预算 201 FF / 340 LUT4。
- `awprot`/`arprot` 忽略；lint sink 不参与功能。

### 14.3 残余风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 写流水少/多一级 | `bvalid` 变 T+1 或 T+3，违反 `F-056` | §5.6/§5.7 方程 + `VH-AXI-06/07` formal/定向测试。 |
| 读数据采样沿错误（T 或 T+2，而非 T+1） | read-after-write 失败或 `rvalid` 偏移 | §5.6/§10 + `VH-AXI-08` formal/TB。 |
| `bvalid_d1_q`/`rvalid_s1_q` 被保持或 alias | BVALID/RVALID 在 T+3 重拉/延伸 | §5.6 pulse 语义 + `VH-AXI-07` 断言；禁止 alias。 |
| `wr_busy_q`/`rd_busy_q` 覆盖不完整 | 同通道第二个请求过早接受，2 outstanding | busy 从 T 到 B/R 握手；`VH-AXI-09`；T+3 断言。 |
| 流水线复位不完整 | 复位后陈旧 B/R | §4.2/§12；`VH-AXI-05` formal/定向。 |
| 读 mux 在完整一拍内仍不收敛 | 需要第三级，读延迟变 3 cycles，违反 `F-055` | 无硬目标；`timing.md` 记录 `araddr_q`→`rdata_s1`；若出现目标，回 S2/G1。 |
| `rd_data` 误接写请求 | read-after-write 失败 | 读 mux 只依赖 `rd_addr` 和状态；`VH-AXI-08`/`VH-REG-05`。 |
| `irq_src_i` 被旁路或加第三级 | CDC/IRQ 语义错误 | `VH-CDC-01` 结构检查 + `VH-IRQ-01` formal/TB。 |
| arming 边界（高穿复位、per-bit）漏测 | 漏中断/多中断 | `VH-IRQ-02` + `model.py` 对比 + 定向测试。 |
| 未使用的 PROT/`rd_ready`/`rd_valid` 造成 lint 噪声 | lint 不干净 | §5.3 sink 和 `coding_plan.md` waiver 策略。 |
| 面积估算偏差 >20% | S2 选型依据减弱 | S5 综合报告复核；超 20% 记录并评估回 A/C。 |

---

## 15. 参考

- `../S1_spec/spec.md`（G1 契约，`F-001`…`F-057`）
- `../S1_spec/regmap.yaml`
- `../S1_spec/model.py`（`WRITE_LATENCY=2`、`READ_LATENCY=2`）
- `../S1_spec/open_questions.md`（D-01…D-28）
- `../S2_arch/architecture.md` §8（2-cycle pipeline、one-cycle pulses、`rdata_s1`/`rresp_s1`、T+2 output）
- `../S2_arch/decision.md`、`../S2_arch/grill.md`
- `fsm.md`、`timing.md`、`coding_plan.md`、`grill.md`
