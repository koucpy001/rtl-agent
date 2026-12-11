# 时序预算：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S3_microarch` |
| Gate | `G2` |
| Owner | `microarchitect` |
| Status | Ready for G2 review |
| Basis | `microarch.md`、`fsm.md`、`../S2_arch/architecture.md` §11（2-cycle 重新基线） |
| Companion artifacts | `microarch.md`、`fsm.md`、`coding_plan.md`、`grill.md` |

本文档给出 S3 的时序预算、关键路径、2-cycle 响应论证和需要关注的结构。任务没有
硬频率目标（S1 A13），因此所有数字都是**综合前估算**，不是 STA 结果，也不声称
timing closure。

---

## 1. 估算口径与假设

| 项目 | 假设 |
|---|---|
| 工艺/库 | 无特定 PDK 或标准单元库；按 4-input LUT 等价估算。 |
| 时钟 | 单 `aclk`；无 PLL、无生成时钟、无门控时钟。 |
| 示意频率 | 100 MHz（T = 10.0 ns），仅用于 sanity check，不是目标。 |
| 每级 LUT4 | 0.35 ns（组合逻辑 + 局部布线，估算）。 |
| 跨模块/全局布线 | 0.60 ns（每个跨 `axi_lite_slave`/`reg_block` 边界的路径加一次）。 |
| 寄存器 setup/clock uncertainty | 0.30 ns（估算，未做 STA）。 |
| 逻辑预算 | 100 MHz 下取 T/2 = 5.0 ns 作为组合逻辑预算，留 50% 余量。 |
| 估算不确定度 | ±30%；综合可能跨模块展平，实际可能更小或更大。 |
| 复位 | `aresetn` 异步置位；`reset_sync` 2FF 同步释放；复位路径不做数据时序预算。 |
| CDC | `irq_src_i` 2FF 和复位释放 2FF 是仅有的 CDC；见 §5。 |
| 流水线 | 固定 2-stage：写 T→T+1→T+2；读 T 地址→T+1 数据→T+2 输出。 |

**重要：** 这些数字用于比较路径相对深度和发现结构风险，不是签核数字。S5 若运行
综合/STA，应以工具报告为准；S8 不把本文档当作 timing closure 证据。

---

## 2. 关键路径预算

| # | 路径 | 起点 | 终点 | 组合级（LUT4） | 估算（ns） | 预算（ns） | 余量（ns） | 说明 |
|---:|---|---|---|---:|---:|---:|---:|---|
| 1 | 读数据 | `araddr_q` → `u_reg_block` 解码 → 8:1 32-bit 读 mux → `rdata_s1` → T+1 沿 → `rdata_q` D | `u_axi_slave.rdata_q` | 4 | 2.3 | 5.0 | 2.7 | **最长路径**；有完整 T+1 周期；跨一次模块边界。 |
| 2 | STATUS 读 | `irq_status_q`/`irq_enable_q` → `irq_o` AND-OR → STATUS mux → 读 mux → `rdata_s1` → `rdata_q` D | `u_axi_slave.rdata_q` | 4 | 2.3 | 5.0 | 2.7 | `STATUS[1]` 使用组合 `irq_o`；T+1 采样。 |
| 3 | 写数据 | `wdata`/`wstrb`（top）→ 字节合并 → `scratch_q`/`scratch2_q` D | `u_reg_block.scratch_q` | 2–3 | 1.9–2.3 | 5.0 | 2.7–3.1 | 字节合并 + 寄存器 D；在 T 沿完成。 |
| 4 | 写响应 | `wr_addr` → `u_reg_block` 解码 → `wr_resp` → `bresp_d1_q` D | `u_axi_slave.bresp_d1_q` | 2 | 1.6 | 5.0 | 3.4 | T 沿捕获；T+2 输出。 |
| 5 | W1C / set-wins | `irq_sync_i`/`ff2_q`/`armed_q` → `irq_rising` → `(status & ~clear) \| rising` → `irq_status_q` D | `u_reg_block.irq_status_q` | 3 | 2.3 | 5.0 | 2.7 | set-priority；同 bit set=1、clear=1 时 next=1。 |
| 6 | `irq_o` 输出 | `irq_status_q`/`irq_enable_q` → AND-OR → `irq_o`（top） | `irq_o` | 2 | 1.6 | 5.0 | 3.4 | 组合输出；有 fanout 到 `STATUS` 读 mux 和顶层端口。 |
| 7 | 读响应 | `araddr_q` → 解码 → `rd_resp` → `rresp_s1` → `rresp_q` D | `u_axi_slave.rresp_q` | 2–3 | 1.9 | 5.0 | 3.1 | T+1 采样；T+2 输出。 |
| 8 | B/R 输出级 | `bresp_d1_q`/`bvalid_d1_q` → `bresp_q`/`bvalid_q` D；`rdata_s1`/`rresp_s1`/`rvalid_s1_q` → output stage D | 响应寄存器 | 1 | 0.95 | 5.0 | 4.05 | T+1 沿装载；1 级。 |
| 9 | READY | `aw_pending_q`/`w_pending_q`/`wr_busy_q`/`rd_busy_q` → AND → `awready`/`wready`/`arready` | 顶层 READY | 1 | 0.95 | 5.0 | 4.05 | 只依赖 flags/busy 和 `rst_ni`；不依赖 VALID。 |
| 10 | `wr_valid` 生成 | `aw_pending_q`/`w_pending_q`/`aw_hs`/`w_hs`/`wr_busy_q`/`wr_ready` → `wr_valid` | `u_reg_block.wr_valid` | 2 | 1.3 | 5.0 | 3.7 | 同周期写请求；不得寄存。 |
| 11 | 复位释放 | `aresetn` → `reset_sync.q1_q` → `q2_q` → `rst_ni` 扇出 | 所有功能/流水线触发器 | 2 FF | N/A | 2 个 `aclk` 沿 | N/A | 异步置位；释放延迟 2 沿；不是数据路径。 |

### 2.1 路径排序与判断

- 最长组合路径是**读数据路径**（#1）和 **STATUS 读路径**（#2），都是 4 级 LUT4。
  与旧契约不同，这条路径从 `araddr_q` 出发，在 T+1 有完整一拍到
  `rdata_s1`/`rdata_q` D；不再要求 `araddr` 输入同沿到 flop。100 MHz 示意假设下
  2.3 ns 估算对 5.0 ns 预算有余量；但这是估算，不是承诺。
- 写数据（#3）和 W1C（#5）是 2–3 级，短于读路径；仍要在综合后检查 `wstrb` 和
  `irq_clear` 的扇出。
- 写响应（#4）在 T 沿捕获到 `bresp_d1_q`；T+1 只做 output-stage 装载（#8）。
- READY（#9）只有 1 级，但扇出到主机；高 fanout 可能使布线延迟成为主要部分。
- `irq_o`（#6）是组合输出，可能驱动板级/中断控制器；片内路径短，片外负载不在
  本预算内。

---

## 3. 2-cycle 响应论证

### 3.1 写响应（T → T+1 → T+2）

要求 `F-017`/`F-056`：写副作用在 AW/W 较晚握手沿 T；`bvalid` 在 T+2 为 1；
`bresp` 在 `bvalid=1` 期间稳定，直到 `bready`。

论证：

1. 在较晚握手沿所在周期 T，`aw_present`/`w_present` 已经为 1（捕获值或本拍
   握手），`wr_busy_q=0`，`wr_valid` 组合为 1。`wr_valid` 没有经过任何寄存器。
2. `reg_block` 在 T 沿用 `wr_valid` 和 `wr_addr`/`wr_data`/`wr_strb` 更新寄存器；
   `wr_resp` 是从 `wr_addr` 解码的组合值，在 T 周期内有效。
3. `axi_lite_slave` 在 T 沿把 `wr_resp` 采进 `bresp_d1_q`，置 `bvalid_d1_q=1`、
   `wr_busy_q=1`。
4. **T+1：** `bvalid_d1_q=1`，但顶层 `bvalid` 来自 `bvalid_q`，仍为 0；
   `bresp` 来自 `bresp_q`，仍为旧值。T+1 沿 output stage 装载
   `bresp_q<=bresp_d1_q`、`bvalid_q<=bvalid_d1_q`；`bvalid_d1_q` 清 0。
5. **T+2：** `bvalid=1`、`bresp` 稳定；若 `bready=1`，B 握手，`bvalid_q` 清 0；
   `wr_busy_q` 清 0。
6. **T+3：** `bvalid=0`、`wr_busy_q=0`、`awready=wready=1`；可接受下一笔写。
7. 没有额外的等待状态；写吞吐为每 3 个周期 1 次（0.333 writes/cycle），这是
   1 outstanding + 2-stage B 流水的固定结果。

关键点：`bvalid_d1_q` 是 one-cycle pulse，`next = wr_valid`，T+1 沿清 0；
**不得**把 `bvalid_d1_q` 直接接到 `bvalid`，也不得让它保持。否则 BVALID 会变成
T+1 或延伸到 T+3，违反 `F-056`。

### 3.2 读响应（T → T+1 → T+2）

要求 `F-017`/`F-055`：AR 握手沿 T 捕获地址；读数据在 T+1 采样；`rvalid` 在 T+2
为 1；`rdata`/`rresp` 在 `rvalid=1` 期间稳定，直到 `rready`。

论证：

1. AR 握手沿 T：`arready=1`、`ar_hs=1`；T 沿 `araddr_q<=araddr`、
   `rd_busy_q<=1`、`rvalid_s1_q<=1`。
2. **T+1：** `rd_valid=rvalid_s1_q=1`、`rd_addr=araddr_q`；`reg_block` 的读 mux
   组合产生 `rd_data`/`rd_resp`；`rdata_s1=rd_data`、`rresp_s1=rd_resp` 是 T+1
   stage-1 组合 sample。T+1 沿 output stage 装载 `rdata_q<=rdata_s1`、
   `rresp_q<=rresp_s1`、`rvalid_q<=rvalid_s1_q`；`rvalid_s1_q` 清 0。
   `rvalid` 仍为 0。
3. **T+2：** `rvalid=1`、`rdata`/`rresp` 稳定；若 `rready=1`，R 握手，
   `rvalid_q` 清 0；`rd_busy_q` 清 0。
4. **T+3：** `rvalid=0`、`rd_busy_q=0`、`arready=1`；可接受下一笔读。
5. 读吞吐为每 3 个周期 1 次（0.333 reads/cycle），与写通道独立。

关键点：`rvalid_s1_q` 是 one-cycle pulse，`next = ar_hs`，T+1 沿清 0；
**不得**把 `rvalid_s1_q` 直接接到 `rvalid`，也不得让它保持。否则 RVALID 会变成
T+1 或延伸到 T+3，违反 `F-055`。

### 3.3 read-after-write at the AR edge

- 写路径和读路径共享 `reg_block` 的地址解码资源（两份独立解码，不是共享中间
  信号），但读 mux 不依赖写请求。
- **T 的写对 T 的读可见：** 写副作用在 T 沿更新状态；T+1 读 mux 看到新状态，
  `rdata_s1` 采样到新值。
- **T+1 的写对该读不可见：** T+1 是数据采样沿；该沿的写副作用在 T+1 沿之后才
  更新状态，`rdata_s1` 采到 pre-edge 旧值。
- 同沿 W1C/IRQ set：T 更新可见；T+1 更新为 pre-edge。
- 同沿读 `STATUS`：`STATUS[0]` 用 T+1 采样的 `CTRL.ENABLE`；`STATUS[1]` 用 T+1
  采样的 `irq_o`。

---

## 4. 流水线与切分

### 4.1 固定 2-stage 流水线

- **写：** T 同周期 `wr_valid` → T 沿写副作用/`bresp_d1_q`/`bvalid_d1_q` →
  T+1 沿 output stage `bresp_q`/`bvalid_q` → T+2 BVALID/B 握手。
- **读：** T 沿 `araddr_q` → T+1 读 mux `rdata_s1`/`rresp_s1` + output stage 装载
  → T+2 RVALID/R 握手。
- 不允许第三级：第三级会把响应变成 3 cycles，违反 `F-055`/`F-056`。
- 不允许减少一级：减少一级会变成 1-cycle 响应，同样违反 `F-055`/`F-056`。
- **T+3 不是响应周期**：T+3 是 B/R 握手完成后的下一请求可接受周期。
  BVALID/RVALID 必须在 T+2，不得拖到 T+3；也不得提前到 T+1。
- `wr_busy_q`/`rd_busy_q` 覆盖 T→B/R 握手，保证下一请求不早于 T+3。

### 4.2 如果未来出现硬频率目标

按以下顺序处理，不得静默改变流水级数：

1. **结构优化：** 把地址解码改成更浅的 one-hot/并行比较；把 8:1 读 mux 改成
   平衡 mux 树；把 `irq_o` 的 AND-OR 提前/复制；减少 `wstrb`/`irq_clear` 扇出。
2. **物理优化：** 模块边界展平、寄存器复制、路径分组；这些不改变周期语义。
3. **改变延迟：** 如果结构优化仍不够，只能增加第三级（3 cycles），这违反
   `F-055`/`F-056`，必须回到 G1 修改契约，再回 S2/S3。
4. **不允许：** 用 false path 掩盖真实功能路径；用时钟频率“看起来够”代替
   STA；在未更新的 spec 下改变响应时序。

### 4.3 切分方案记录

| 路径 | 是否切分 | 切分后延迟 | 影响 |
|---|---|---|---|
| 写响应 | 已切 2 级（T/T+1/T+2） | 2 cycles | 符合 `F-056`；第三级 → 3 cycles 违反。 |
| 读数据 | 已切 2 级（T 地址/T+1 数据/T+2 输出） | 2 cycles | 符合 `F-055`；第三级 → 3 cycles 违反。 |
| `irq_o` | 否 | 组合 | 切分会把 `irq_o` 变成寄存器输出，违反 `F-043`。 |
| READY | 否 | 组合 | busy/pending 组合；切分可能增加握手延迟。 |
| CDC | 不适用 | 2FF | 固定 2FF；不增加第三级。 |

---

## 5. 时钟、复位与 CDC/RDC 约束

### 5.1 时钟

- 唯一时钟 `aclk`；无生成时钟、门控时钟、第二时钟域。
- 100 MHz 是示意，不是目标；没有 PLL/clock uncertainty 的正式约束。
- 所有功能/流水线触发器使用 `posedge aclk`；没有 negedge 逻辑。

### 5.2 复位

- `aresetn` 异步置位；`reset_sync` 的 `q1_q`/`q2_q` 由 `aresetn` 异步清 0；
  `rst_ni=q2_q` 在 2 个 `aclk` 沿后释放。
- `rst_ni` 是唯一内部复位，扇出到 `u_axi_slave`、`u_reg_block`、`u_irq_sync`。
- 复位释放是同步的；功能触发器/流水线寄存器用 `rst_ni` 异步复位，等价于
  “异步置位、同步释放”。
- 复位清除 `wr_busy_q`、`rd_busy_q`、`bvalid_d1_q`、`bresp_d1_q`、`bvalid_q`、
  `bresp_q`、`araddr_q`、`rvalid_s1_q`、`rdata_q`、`rresp_q`、`rvalid_q`；
  `rdata_s1`/`rresp_s1` 是组合 sample，不是 flop。
- 复位路径不做数据时序预算；但 S5/S8 应检查 `rst_ni` 的 fanout/负载，必要时
  复制缓冲（不改变逻辑）。

### 5.3 CDC 约束（供 S5/S8 STA 使用）

本阶段没有运行 STA；以下是意图，不是已执行的约束：

| 路径 | 约束 | 说明 |
|---|---|---|
| `irq_src_i` → `u_irq_sync.ff1_q` D | `set_false_path -from [get_ports irq_src_i]` 或 `set_max_delay -datapath_only <one aclk period>` | 异步输入；2FF 第一级。不要用 false path 掩盖第二级到功能的路径。 |
| `u_irq_sync.ff1_q` → `ff2_q` | 正常时序 | 2FF 内部级；`ASYNC_REG` 仅辅助综合，不替代约束。 |
| `u_irq_sync.ff2_q` → `u_reg_block.ff2_q`/边沿检测 | 正常时序 | 同步后的功能路径。 |
| `aresetn` → `u_reset_sync.q1_q/q2_q` | 异步复位；通常 `set_false_path -from [get_ports aresetn]` | 复位不是数据 CDC。 |
| `reset_sync.q2_q` → 所有功能/流水线触发器 | 正常复位分配 | 同步释放；检查 fanout。 |

RDC 规则：

- `aresetn` 不直接复位功能触发器；只进 `u_reset_sync.arst_ni`。
- `rst_ni` 只由 `u_reset_sync` 驱动。
- `irq_src_i` 只进 `u_irq_sync.d_i`。
- `sync2_ff`/`reset_sync` 两级之间无组合逻辑。
- 没有其他 CDC/同步器/异步 FIFO。

---

## 6. 需要关注的路径与触发条件

| 路径 | 为什么关注 | 触发条件 | 首选动作 |
|---|---|---|---|
| 读数据 `araddr_q` → 解码 → 8:1 mux → `rdata_s1` → `rdata_q` | 最长组合路径；跨模块边界；有完整 T+1 周期 | 出现硬频率目标；综合报告显示该路径为 critical | 优化解码/mux；不加第三级；若仍不够，回 G1。 |
| STATUS 读（`irq_o` → mux） | `irq_o` 是组合 AND-OR，增加 2 级 | 读 `STATUS` 频繁；`irq_o` fanout 大 | 复制/平衡 `irq_o`；保持组合语义。 |
| W1C/set-wins → `irq_status_q` | set-priority `(status & ~clear) \| rising`；同沿 set/clear 仲裁；`irq_clear` 来自写解码 | 高频写 `IRQ_STATUS` + IRQ 活动 | 检查 `irq_clear` 扇出；必要时复制解码。 |
| `wr_resp` → `bresp_d1_q` | 跨模块组合路径；T 沿捕获 | 写吞吐高；地址解码深 | 保持 `wr_resp` 只依赖地址；不要把 `wr_ok` 放进响应。 |
| B/R output stage | T+1 沿装载；`bvalid_d1_q`/`rvalid_s1_q` 不得 alias | 任何实现 | 保持 1 级 output stage；pulse 不保持、不 alias。 |
| READY → 主机 | 1 级但高 fanout；`wr_busy_q`/`rd_busy_q` 覆盖 T→握手 | 多主机/长走线 | 复制 READY 缓冲；不改变方程。 |
| `irq_o` → 顶层/中断控制器 | 组合输出，片外负载未知 | 板级 fanout 大 | 片内保持组合；片外如需同步由系统负责（超出范围）。 |
| `rst_ni` 扇出 | 高 fanout 复位，含全部流水线寄存器 | 所有功能触发器 | 复位缓冲/复制；保持异步置位、同步释放。 |
| `irq_src_i` → `ff1_q` | 异步 CDC | 任何实现 | 2FF + `ASYNC_REG` + 正确约束；不加第三级。 |

---

## 7. 估算边界与失效条件

本文档的数字在以下条件下失效或需要重算：

- 出现硬频率目标（例如 >100 MHz 或指定工艺库）；必须做 STA，不能沿用本估算。
- 综合工具把模块边界展平或复制逻辑，实际路径深度与估算不同。
- 读 mux 改为不同结构（one-hot、分级 mux、寄存器输出），路径深度变化。
- 增加寄存器数量、地址位宽、数据位宽或多 outstanding；读 mux/解码规模变化。
- 增加/减少流水级数；2-cycle 契约变化，必须回 G1。
- 增加新的 CDC 或改变 2FF 深度；CDC 约束和延迟变化。
- 复位策略改变（同步复位、复位缓冲、门控复位）；复位 fanout 变化。
- 使用不同的标准单元库/工艺节点；每级延迟假设不成立。

在这些条件出现时，S5 必须记录综合/STA 结果；如果影响 2-cycle 响应或接口契约，
回到 S2/G1，不得静默修改。

---

## 8. 结论

- 本设计没有硬频率目标；100 MHz 只是示意。
- 最长路径是读数据/STATUS 读，估算 4 级 LUT4、2.3 ns；从 `araddr_q` 到
  `rdata_s1`/`rdata_q` 有完整 T+1 周期，不是 timing closure 声明。
- 2-cycle 响应由“T 请求/副作用 → T+1 stage-1 采样/装载 → T+2 output VALID”
  保证；每通道约 3 cycles/事务，0.333/0.667；没有额外等待状态。
- 任何增加第三级或减少一级都会违反 `F-055`/`F-056`；必须回到 G1。
- CDC 只有两条 2FF 路径；约束和结构检查见 §5 与 `microarch.md` §4。
