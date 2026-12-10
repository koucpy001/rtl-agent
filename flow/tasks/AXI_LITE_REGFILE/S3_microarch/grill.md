# 设计拷问记录：AXI_LITE_REGFILE / S3_microarch

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S3_microarch` |
| 主持人 | microarchitect（自我拷问 + 文档化） |
| 参与人 | microarchitect；输入来自 G1 冻结契约、S1 `model.py`、S2 方案 B |
| 日期 | 2026-12-10 |
| 依据 | `../S1_spec/spec.md`、`../S1_spec/regmap.yaml`、`../S1_spec/model.py`、`../S1_spec/open_questions.md`、`../S2_arch/architecture.md`、`../S2_arch/decision.md`、`microarch.md`、`fsm.md`、`timing.md`、`coding_plan.md` |

## 1. 本轮目标

在 G2 之前确认以下 S3 决定，且不改变 G1/S2 的冻结边界：

- 写/读通道用 flags 还是枚举 FSM；非法状态如何定义和恢复；
- 同拍 AW+W、AW 先到、W 先到、`wr_valid` 优先级的精确语义；
- 读数据捕获、read-before-write、W1C set-wins、per-bit arming；
- 复位扇出、READY gating、`irq_o` gating；
- 未使用 PROT 的 lint 策略、lint/综合门槛、formal 钩子；
- 1-cycle 响应和时序风险。

## 2. 问题与决议

| ID | 问题 | 回答/证据 | 决议 | 状态 | Owner |
|---|---|---|---|---|---|
| GQ-S3-01 | 写/读通道应该用枚举 FSM 还是 flags？ | 写通道的自然状态只有 `aw_pending_q`/`w_pending_q`/`bvalid_q` 三个标志，读通道只有 `rvalid_q`；总共 8 种写组合、2 种读组合。`awready`/`wready`/`arready` 是 flags 的简单组合函数；`wr_valid`/`rd_valid` 是 flags 与握手的组合函数。枚举 FSM 仍需要等价的组合译码，且增加“非法编码”证明负担。`fsm.md` §1 给出等价状态标签，RTL 直接用 flags。 | 采用 flags；不增加 `state_q`。`fsm.md` 枚举等价状态和合法集合。 | resolved | microarchitect |
| GQ-S3-02 | 当 `wr_valid=1` 且同拍 AW/W 握手时，应该捕获新请求还是消费当前请求？ | `wr_valid` 表示当前拍恰好有一个完整写请求（AW+W 都 present）；同拍握手属于这次写，必须被消费，不能再存入 pending。方程：`aw_pending_q <= (aw_pending_q \| aw_hs) & ~wr_valid`；只有 `aw_hs & ~wr_valid` 才捕获 `awaddr_q`。否则会多出一笔写。 | 写 fire 优先于捕获；`fsm.md` §3.1 明确。 | resolved | microarchitect |
| GQ-S3-03 | 同拍 AW+W 如何保证只产生一次写、不重复、不丢失？ | `W_IDLE` 下 `aw_hs=w_hs=1` → `aw_present=w_present=1` → `wr_valid=1`；`aw_pending_q`/`w_pending_q` 同沿清 0；`awaddr_q`/`wdata_q` 不捕获（`~wr_valid`）；`bresp_q<=wr_resp`、`bvalid_q<=1`。T+1 只有一次 B。`fsm.md` §4.1 给出周期表。 | 同拍 AW+W 走 `W_IDLE → W_B_PENDING`；只发一次 `wr_valid`。 | resolved | microarchitect |
| GQ-S3-04 | AW 先到或 W 先到时，地址/数据/字节选通如何选择？ | 先到的通道存入 `awaddr_q` 或 `wdata_q`/`wstrb_q`，对应 pending 置 1；后到的通道在握手拍直接使用当前输入。`wr_addr = aw_pending_q ? awaddr_q : awaddr`，`wr_data = w_pending_q ? wdata_q : wdata`，`wr_strb = w_pending_q ? wstrb_q : wstrb`。`fsm.md` §4.2/§4.3 给出周期表。 | 捕获值优先；后到握手值直接消费；不额外捕获。 | resolved | microarchitect |
| GQ-S3-05 | B/R 反压时哪些信号保持？READY 何时恢复？ | `bvalid_q=1` 时 `awready=wready=0`，`bvalid`/`bresp` 保持到 `bready`；B 握手后 `bvalid_q=0`，下一拍 READY=1。`rvalid_q=1` 时 `arready=0`，`rvalid`/`rdata`/`rresp` 保持到 `rready`。`fsm.md` §4.4/§5.2。 | 1 outstanding + 保持载荷；没有额外等待状态。 | resolved | microarchitect |
| GQ-S3-06 | 读数据在什么时候捕获？`rd_data` 是否寄存？ | AR 握手沿所在周期 `ar_hs=1`、`rd_valid=1`、`rd_addr=araddr`；`reg_block` 组合产生 `rd_data`/`rd_resp`；`axi_lite_slave` 在该沿采进 `rdata_q`/`rresp_q`。`rd_data` 不寄存，否则读延迟变 2 cycles。`fsm.md` §5.3。 | 同沿组合读 + 同沿捕获；`rvalid` 下一周期。 | resolved | microarchitect |
| GQ-S3-07 | 同沿读写如何保证 read-before-write？ | `reg_block` 的读 mux 只依赖 `rd_addr` 和当前寄存器状态；不引用 `wr_valid`/`wr_addr`/`wr_data`/`wr_strb`/`wr_resp`。同沿所有状态用非阻塞赋值更新，`rdata_q` 采到旧值。`microarch.md` §10 给出 5 点论证；`VH-REG-05` 用 formal 检查 `rd_data` 与写请求无关。 | 结构保证，不依赖 TB 调用顺序。 | resolved | microarchitect |
| GQ-S3-08 | W1C 与同沿 IRQ set 的优先级如何实现？ | `irq_status_q <= (irq_status_q & ~irq_clear) \| irq_rising`；先 AND ~clear 再 OR set，同 bit 同沿 **set=1、clear=1 时 next=1**（set 胜）。`irq_rising = irq_sync_i & ~ff2_q & armed_q`；`irq_clear` 只在 `wr_ok && word==4 && wr_strb[0]` 时为 `wr_data[3:0]`。clear-priority 顺序（先 OR set 再 AND ~clear）会得到 clear-wins，违反 `F-039`，不得使用。`fsm.md`/`microarch.md` §9.1。 | set 胜；W1C 不能置位；lane 0 控制。 | resolved | microarchitect |
| GQ-S3-09 | per-bit arming 为什么是“第三个沿”？高穿复位的 bit 如何只阻止自己？ | `arm_count_q` 复位 0；第 1、2 个 `aclk` 沿只递增到 2；第 3 个沿起 `armed_q <= armed_q \| ~irq_sync_i`（current `ff2`，不是 next-state）。某 bit 在第三个沿仍为高，该 bit 的 `~irq_sync_i` 为 0，不置 armed；其他 current `ff2=0` 的 bit 正常置 1。`ff2_q <= irq_sync_i` 每沿更新；`irq_status_q` set 使用 old `armed_q`。`microarch.md` §9.2；`model.py` 的 `sample_irq_src()` 顺序一致。 | per-bit arming，第三个沿，current `ff2`；高 bit 只阻止自己。 | resolved | microarchitect |
| GQ-S3-10 | 复位如何扇出？内部复位期间 READY 为什么是 0？ | `reset_sync` 的两级 `q1_q`/`q2_q` 由 `aresetn` 异步清 0，`rst_ni=q2_q`；`rst_ni` 扇出到 slave/reg_block/irq_sync。`awready/wready/arready` 方程都含 `rst_ni`，所以内部复位期间为 0。`aresetn` 不直接进功能触发器。`microarch.md` §4.2、§12。 | 异步置位、2FF 同步释放；READY 由 `rst_ni` gating。 | resolved | microarchitect |
| GQ-S3-11 | `irq_o` 为什么加 `rst_ni`？会不会违反“组合输出”或 `STATUS[1]`？ | `irq_o = rst_ni && \|(irq_status_q & irq_enable_q)`。`rst_ni=0` 时强制 0，满足 `F-005`/`F-052`；`rst_ni=1` 时就是纯组合 OR-AND，满足 `F-043`。`STATUS` 读只在 `rst_ni=1` 时被捕获，`STATUS[1]` 使用当前 `irq_o`；同沿读用旧值。`microarch.md` §9.3；`VH-IRQ-03`。 | 保留 `rst_ni` gating；不是寄存器，不加毛刺过滤。 | resolved | microarchitect |
| GQ-S3-12 | `awprot`/`arprot` 未使用，lint 怎么处理？ | 在 `axi_lite_slave` 内用 `assign unused_prot = ^{awprot, arprot};` sink；不参与功能。Verilator 若对 sink 本身报 `UNUSEDSIGNAL`，用局部 `lint_off/on` 或精确 waiver；不得全局关闭。`coding_plan.md` §3.5/§4.1。 | 文档化 sink + 精确 waiver；不改功能。 | resolved | microarchitect |
| GQ-S3-13 | lint/综合哪些警告是硬失败？哪些可以 waiver？ | 硬失败：`LATCH`、`MULTIDRIVEN`、`UNDRIVEN`、`WIDTH`、`CASEINCOMPLETE`、`BLKSEQ`、`COMBDLY`、`PINMISSING`。只允许 `awprot`/`arprot`/`rd_valid` 的 unused sink waiver。Yosys `check -assert` 必须通过，无 latch/多驱/悬空/组合环。`coding_plan.md` §4。 | 采用硬门槛；waiver 只针对文档化 unused。 | resolved | microarchitect |
| GQ-S3-14 | formal 钩子如何暴露？假设会不会太强？ | 钩子用层次化路径（`u_axi_slave.*`、`u_reg_block.*`、`u_irq_sync.*`）和 SVA；`VH-AXI-*`/`VH-REG-*`/`VH-IRQ-*`/`VH-RST-*`/`VH-CDC-*` 在 `coding_plan.md` §5 定义。假设只保留主机合规、合法复位序列、`irq_src_i` 任意异步 level；不假设掉待证性质（如“irq_src_i 不会在沿附近变化”）。`../S2_arch/architecture.md` §13.4。 | 分层 formal + 定向/随机 TB；S4 审核假设/深度。 | resolved | microarchitect |
| GQ-S3-15 | flags 有非法组合，如何定义“非法状态恢复”？ | 合法写状态 4 个；`W_BOTH_PENDING`/`W_B_*` 不可达：B 只由 `wr_valid` 置位，而同沿清两个 pending；B pending 时 READY=0，阻止新 pending。若故障强制进入：`110`（`W_BOTH_PENDING`）下一拍 fire 一笔写并清两个 pending；`101`（B+AW pending）在 B 完成后回到 `W_AW_PENDING`，只等 W，不立即 fire；`011`（B+W pending）回到 `W_W_PENDING`，只等 AW；`111`（B+两个 pending）在 B 完成后 fire 一笔写并清 pending。均不会死锁；最终恢复是 `rst_ni=0` 清所有 flags。`fsm.md` §7。 | 不增加检测/纠错逻辑；用不变量证明合法集合；复位是最终恢复。 | resolved | microarchitect |
| GQ-S3-16 | 为什么 CDC 固定 2FF、不加第三级？约束怎么写？ | S1 A16/A17 固定 2FF；`sync2_ff` 只做 `ff1->ff2`，`reg_block` 的 `ff2_q` 是边沿检测历史，不是第三级同步。`reset_sync` 也是 2FF，异步置位、同步释放。约束：`irq_src_i` 到 `ff1_q` 用 false path 或 max delay；`ASYNC_REG` 只辅助综合；不复用 `sync2_ff` 做复位。`microarch.md` §4.3/§5.4/§5.5；`timing.md` §5.3。 | 固定两条 2FF；不加第三级；约束与结构匹配。 | resolved | microarchitect |
| GQ-S3-17 | `wr_ready`/`rd_ready` 恒为 `rst_ni` 是否安全？未来变了怎么办？ | 本设计 `reg_block` 每周期都能接受请求，所以 `wr_ready=rd_ready=rst_ni`。任何握手发生时 `rst_ni=1`，因此 `wr_valid=aw_present&w_present&~bvalid_q`、`rd_valid=ar_hs`，不会丢请求。若未来 `ready` 依赖 `valid` 或内部 full，当前 1-deep 没有 skid buffer，会丢请求；必须回 S2 重新设计。`microarch.md` §5.6。 | 保持常量 ready；不支持内部等待；变更回 S2。 | resolved | microarchitect |
| GQ-S3-18 | 1-cycle 响应靠什么保证？读路径不收敛怎么办？ | 写：`wr_valid` 同周期 → `reg_block` 同沿写 → `bresp_q` 同沿捕获 → `bvalid` 下一周期。读：`rd_data` 组合 → `rdata_q` 同沿捕获 → `rvalid` 下一周期。没有流水线。若硬频率下读 mux 不收敛，只能优化解码/mux 或回 G1 改 2-cycle；不得静默流水化。`timing.md` §3/§4。 | 1-cycle 由同周期请求 + 同沿捕获保证；切分必须回 G1。 | resolved | microarchitect |

## 3. 未决项

无。18 个问题全部 resolved；`S3_microarch/manifest.yaml` 的 `open_questions`
为空，`blockers` 为空。没有需要人类在 G2 前裁决的开放问题。

## 4. 因拷问而改变的决议

本轮拷问把以下实现细节显式化，并写入 `microarch.md`/`fsm.md`/`coding_plan.md`：

- **接口/寄存器：** 无变化；顶层端口、寄存器映射、响应编码、错误优先级保持 G1。
- **微架构：**
  - 写/读通道采用 flags，不增加枚举 `state_q`；等价状态标签只用于文档/断言。
  - `wr_valid` 消费优先于同通道 pending 捕获；捕获条件为 `hs & ~wr_valid`。
  - `aw_pending_q`/`w_pending_q` 的 next-state 显式 `& ~wr_valid`；避免同拍
    AW+W 产生重复 pending。
  - `bvalid_q` 置位优先于清除；`rvalid_q` 置位优先于清除；两者互斥条件写明。
  - `reg_block` 的 `wr_ready`/`rd_ready` 固定 `rst_ni`；`rd_valid` 只做 lint
    sink，不进入读路径。
  - `irq_status_q` 使用 set-priority 单表达式 `(irq_status_q & ~irq_clear) | irq_rising`；
    同 bit set=1、clear=1 时 next=1（set 胜）。`irq_o` 加 `rst_ni` gating。
  - per-bit arming 明确“第三个沿、current `ff2`、old `armed_q` 参与 set”。
  - 非法 flags 组合给出自然 drain 和复位恢复；不增加检测/纠错逻辑。
- **验证计划：**
  - `F-001`…`F-054` 全部映射到模块和 `VH-*` 钩子；无 orphan。
  - 断言/覆盖候选写入 `coding_plan.md` §5，S4 负责 `VF-xxx`/`VC-xxx`。
- **时序：**
  - 读数据/STATUS 读是 4 级 LUT4 的最长路径；100 MHz 只是示意，不声称
    timing closure。
  - 任何读/写流水化都违反 `F-017`，必须回 G1。

## 5. 对 Gate 的影响

G2 审核时必须检查：

1. `microarch.md`/`fsm.md` 是否实现 S2 `architecture.md` §8.6 的同周期
   `wr_valid`/`rd_valid` 契约，且没有把请求寄存成脉冲。
2. `fsm.md` 是否覆盖同拍 AW+W、AW 先到、W 先到、B/R 反压、复位和非法 flags
   组合；每个非法组合是否有恢复路径。
3. `microarch.md` 的接口表是否与 G1 端口/位宽/复位值完全一致；`awprot`/`arprot`
   是否只做 lint sink。
4. `microarch.md` §13 的 `F-001`…`F-054` 追踪是否无 orphan；每个钩子是否在
   `coding_plan.md` §5 有定义。
5. `timing.md` 是否记录读路径、W1C/`irq_o` 路径、写响应路径和 1-cycle 论证；
   是否明确“无硬频率目标、估算非 STA”。
6. `coding_plan.md` 是否保持 `sync2_ff`/`reset_sync` 两个独立模块、top 命名实例、
   1-deep buffer、无 FIFO/skid buffer。
7. CDC 结构：`irq_src_i` 只进 `u_irq_sync`，`aresetn` 只进 `u_reset_sync`，
   `rst_ni` 只由 `u_reset_sync` 驱动。
8. 如果 S3 发现需要改接口/寄存器/响应策略，是否回到 G1；如果改模块边界/CDC
   放置，是否回到 S2。
