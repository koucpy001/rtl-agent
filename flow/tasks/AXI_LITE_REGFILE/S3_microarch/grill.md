# 设计拷问记录：AXI_LITE_REGFILE / S3_microarch

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S3_microarch` |
| 主持人 | microarchitect（自我拷问 + 文档化） |
| 参与人 | microarchitect；输入来自重新批准的 G1、重新基线的 S2、S1 `model.py` |
| 日期 | 2026-12-11（G1 2-cycle 重新批准后） |
| 依据 | `../S1_spec/spec.md`（F-001…F-057）、`../S1_spec/regmap.yaml`、`../S1_spec/model.py`、`../S1_spec/open_questions.md`（D-01…D-28）、`../S2_arch/architecture.md` §8、`../S2_arch/decision.md`、`../S2_arch/grill.md`、`microarch.md`、`fsm.md`、`timing.md`、`coding_plan.md` |

## 1. 本轮目标

在 G2 之前确认以下 S3 决定，且不改变重新批准的 G1/S2 冻结边界：

- 2-cycle 写/读流水线的阶段划分、pulse 语义、busy 覆盖和 T+2/T+3 规则；
- 写/读通道 flags/状态标签、非法组合和恢复；
- read-after-write at the AR edge 的 T/T+1 可见性；
- W1C set-wins、per-bit arming、复位/流水线复位；
- READY pending 选择、CDC、lint/synth、formal 钩子和吞吐代价。

## 2. 问题与决议

| ID | 问题 | 回答/证据 | 决议 | 状态 | Owner |
|---|---|---|---|---|---|
| GQ-S3-01 | 2-cycle 流水后，写/读通道应该用枚举 FSM 还是 flags？ | 写通道由 `aw_pending_q`/`w_pending_q`/`wr_busy_q`/`bvalid_d1_q`/`bvalid_q` 组成；读通道由 `rd_busy_q`/`rvalid_s1_q`/`rvalid_q` 组成。状态空间仍然很小，`awready`/`wready`/`arready`/`wr_valid`/`rd_valid` 都是 flags 的简单函数。枚举 FSM 仍需要等价的组合译码和“非法编码”证明。`fsm.md` §1 给出等价状态标签。 | 采用 flags；不增加 `state_q`。`fsm.md` 枚举 `W_IDLE`/`W_AW_PENDING`/`W_W_PENDING`/`W_B_DELAY`/`W_B_PENDING` 和 `R_IDLE`/`R_SAMPLE`/`R_PENDING`。 | resolved | microarchitect |
| GQ-S3-02 | `wr_valid` 与同拍 AW/W 握手同时发生时，应该捕获新请求还是消费当前请求？ | `wr_valid` 表示当前拍恰好有一个完整写请求（AW+W 都 present）；同拍握手属于这次写，必须被消费，不能再存入 pending。方程：`aw_pending_q <= (aw_pending_q \| aw_hs) & ~wr_valid`；只有 `aw_hs & ~wr_valid` 才捕获 `awaddr_q`。否则会多出一笔写。 | 写 fire 优先于捕获；`fsm.md` §3.1 明确。 | resolved | microarchitect |
| GQ-S3-03 | 同拍 AW+W 如何保证 T 只写一次、T+2 才 BVALID？ | `W_IDLE` 下 `aw_hs=w_hs=1` → `wr_valid=1`；T 沿写副作用、`bresp_d1_q<=wr_resp`、`bvalid_d1_q<=1`、`wr_busy_q<=1`；T+1 周期 `bvalid_d1_q=1`、`bvalid=0`；T+1 沿 output stage 装载 `bvalid_q<=1`；T+2 `bvalid=1`。`fsm.md` §4.1 给出周期表。 | 同拍 AW+W 走 `W_IDLE → W_B_DELAY → W_B_PENDING`；T+2 BVALID，T+3 下一请求。 | resolved | microarchitect |
| GQ-S3-04 | AW 先到或 W 先到时，地址/数据/字节选通如何选择？ | 先到的通道存入 `awaddr_q` 或 `wdata_q`/`wstrb_q`，对应 pending 置 1；后到的通道在握手拍直接使用当前输入。`wr_addr = aw_pending_q ? awaddr_q : awaddr`，`wr_data = w_pending_q ? wdata_q : wdata`，`wr_strb = w_pending_q ? wstrb_q : wstrb`。`fsm.md` §4.2/§4.3 给出周期表。 | 捕获值优先；后到握手值直接消费；不额外捕获。 | resolved | microarchitect |
| GQ-S3-05 | B/R 反压时哪些信号保持？READY 何时恢复？ | `bvalid_q=1` 时 `awready=wready=0`、`wr_busy_q=1`，`bvalid`/`bresp` 保持到 `bready`；B 握手后 `bvalid_q=0`、`wr_busy_q=0`，下一拍 READY=1。`rvalid_q=1` 时 `arready=0`、`rd_busy_q=1`，`rvalid`/`rdata`/`rresp` 保持到 `rready`。`fsm.md` §4.4/§5.2。 | 1 outstanding + 保持载荷；busy 覆盖 T→握手；T+3 下一请求。 | resolved | microarchitect |
| GQ-S3-06 | 读地址和读数据分别在哪一拍采样？`rdata_s1` 是 flop 吗？ | AR 沿 T 捕获 `araddr_q`；T+1 `rd_valid=rvalid_s1_q=1`、`rd_addr=araddr_q`，`reg_block` 组合产生 `rd_data`/`rd_resp`；`rdata_s1`/`rresp_s1` 是 T+1 stage-1 组合 sample（不是 flop）；T+1 沿 output stage 装载 `rdata_q`/`rresp_q`/`rvalid_q`；T+2 `rvalid=1`。`fsm.md` §5.3。 | T 地址、T+1 数据、T+2 RVALID；`rdata_s1`/`rresp_s1` 组合，不 reset。 | resolved | microarchitect |
| GQ-S3-07 | 同沿读写如何保证 read-after-write at the AR edge？ | AR 沿 T、数据采样 T+1。T 的写副作用在 T 沿更新状态，T+1 读 mux 看到新状态；T+1 的写副作用在 T+1 沿之后才更新，`rdata_s1` 在 T+1 采到 pre-edge 旧值。读 mux 只依赖 `rd_addr=araddr_q` 和当前状态，不引用写请求。`microarch.md` §10；`VH-AXI-08`/`VH-REG-05`。 | T 写可见、T+1 写 pre-edge；W1C/IRQ/STATUS 同理；结构保证。 | resolved | microarchitect |
| GQ-S3-08 | W1C 与同沿 IRQ set 的优先级如何实现？ | `irq_status_q <= (irq_status_q & ~irq_clear) \| irq_rising`；先 AND ~clear 再 OR set，同 bit 同沿 **set=1、clear=1 时 next=1**（set 胜）。`irq_rising = irq_sync_i & ~ff2_q & armed_q`；`irq_clear` 只在 `wr_ok && word==4 && wr_strb[0]` 时为 `wr_data[3:0]`。clear-priority 顺序（先 OR set 再 AND ~clear）会得到 clear-wins，违反 `F-039`，不得使用。`fsm.md`/`microarch.md` §9.1。 | set 胜；W1C 不能置位；lane 0 控制。 | resolved | microarchitect |
| GQ-S3-09 | per-bit arming 为什么是“第三个沿”？高穿复位的 bit 如何只阻止自己？ | `arm_count_q` 复位 0；第 1、2 个 `aclk` 沿只递增到 2；第 3 个沿起 `armed_q <= armed_q \| ~irq_sync_i`（current `ff2`，不是 next-state）。某 bit 在第三个沿仍为高，该 bit 的 `~irq_sync_i` 为 0，不置 armed；其他 current `ff2=0` 的 bit 正常置 1。`ff2_q <= irq_sync_i` 每沿更新；`irq_status_q` set 使用 old `armed_q`。`microarch.md` §9.2；`model.py` 的 `sample_irq_src()` 顺序一致。 | per-bit arming，第三个沿，current `ff2`；高 bit 只阻止自己。 | resolved | microarchitect |
| GQ-S3-10 | 复位如何扇出？2-cycle 流水线在复位时怎么处理？ | `reset_sync` 的两级 `q1_q`/`q2_q` 由 `aresetn` 异步清 0，`rst_ni=q2_q`；`rst_ni` 扇出到 slave/reg_block/irq_sync。所有 stage-1/control 和 output-stage 寄存器、busy、pending、IRQ 状态都由 `rst_ni` 异步清 0；`rdata_s1`/`rresp_s1` 是组合 sample，不是 flop。`awready/wready/arready` 方程都含 `rst_ni`。`microarch.md` §4.2、§12；`fsm.md` §8。 | 异步置位、2FF 同步释放；流水线全部复位；复位后无陈旧 B/R。 | resolved | microarchitect |
| GQ-S3-11 | `irq_o` 为什么加 `rst_ni`？会不会违反“组合输出”或 `STATUS[1]`？ | `irq_o = rst_ni && \|(irq_status_q & irq_enable_q)`。`rst_ni=0` 时强制 0，满足 `F-005`/`F-052`；`rst_ni=1` 时就是纯组合 OR-AND，满足 `F-043`。`STATUS` 数据在 T+1 采样；T 的 `IRQ_ENABLE`/`IRQ_STATUS` 更新可见，T+1 的更新为 pre-edge。`microarch.md` §9.3；`VH-IRQ-03`/`VH-AXI-08`。 | 保留 `rst_ni` gating；不是寄存器，不加毛刺过滤；T+1 采样。 | resolved | microarchitect |
| GQ-S3-12 | `awprot`/`arprot` 未使用，lint 怎么处理？ | 在 `axi_lite_slave` 内用 `assign unused_prot = ^{awprot, arprot};` sink；不参与功能。Verilator 若对 sink 本身报 `UNUSEDSIGNAL`，用局部 `lint_off/on` 或精确 waiver；不得全局关闭。`VH-PROT-01` 做各 8 值 × 读写 × mapped/RO/unmapped 扫描。`coding_plan.md` §3.5/§4.1。 | 文档化 sink + 精确 waiver；`VH-PROT-01` 覆盖 F-008。 | resolved | microarchitect |
| GQ-S3-13 | lint/综合哪些警告是硬失败？哪些可以 waiver？ | 硬失败：`LATCH`、`MULTIDRIVEN`、`UNDRIVEN`、`WIDTH`、`CASEINCOMPLETE`、`BLKSEQ`、`COMBDLY`、`PINMISSING`。只允许 `awprot`/`arprot`/`rd_valid` 的 unused sink waiver。Yosys `check -assert` 必须通过，无 latch/多驱/悬空/组合环。面积预算按 S2 的 201 FF / 340 LUT4。`coding_plan.md` §4。 | 采用硬门槛；waiver 只针对文档化 unused。 | resolved | microarchitect |
| GQ-S3-14 | formal 钩子如何暴露？假设会不会太强？ | 钩子用层次化路径（`u_axi_slave.*`、`u_reg_block.*`、`u_irq_sync.*`）和 SVA；`VH-AXI-*`/`VH-REG-*`/`VH-IRQ-*`/`VH-RST-*`/`VH-CDC-*` 在 `coding_plan.md` §5 定义。新增 `VH-AXI-06/07/08/09` 覆盖 T+2、pulse、read-after-write、busy/T+3。假设只保留主机合规、合法复位序列、`irq_src_i` 任意异步 level；不假设掉 T+2/read-after-write 待证性质。`../S2_arch/architecture.md` §13.4。 | 分层 formal + 定向/随机 TB；S4 审核假设/深度。 | resolved | microarchitect |
| GQ-S3-15 | flags 有非法组合，2-cycle 流水下如何定义“非法状态恢复”？ | 合法写状态 5 个、读状态 3 个；`wr_busy_q` 与 pending 共存、`bvalid_d1_q & bvalid_q`、`rvalid_s1_q & rvalid_q`、pulse 保持超过 1 拍均不可达。若故障强制进入：写 busy+pending 且 `bvalid_q=1` 时，B 握手清 busy 后回到对应 pending 等待/drain；若 busy 在 `bvalid_q=0` 时被故障置 1，没有握手可清 busy，只有复位恢复；读 `rd_busy_q` 卡住（`rvalid_q=0`）同理。pulse+output 同时有效由 output stage 的 `if (bvalid_d1_q)` 优先级处理，下一拍 pulse 清 0，B/R 握手后 output 清 0；不会死锁。最终恢复是 `rst_ni=0` 清所有 flags/流水线。`fsm.md` §7。 | 不增加检测/纠错逻辑；用不变量证明合法集合；复位是最终恢复。 | resolved | microarchitect |
| GQ-S3-16 | 为什么 CDC 固定 2FF、不加第三级？约束怎么写？ | S1 A16/A17 固定 2FF；`sync2_ff` 只做 `ff1->ff2`，`reg_block` 的 `ff2_q` 是边沿检测历史，不是第三级同步。`reset_sync` 也是 2FF，异步置位、同步释放。约束：`irq_src_i` 到 `ff1_q` 用 false path 或 max delay；`ASYNC_REG` 只辅助综合；不复用 `sync2_ff` 做复位。`microarch.md` §4.3/§5.4/§5.5；`timing.md` §5.3。 | 固定两条 2FF；不加第三级；约束与结构匹配。 | resolved | microarchitect |
| GQ-S3-17 | `wr_ready`/`rd_ready` 恒为 `rst_ni` 是否安全？未来变了怎么办？ | 本设计 `reg_block` 每周期都能接受请求，所以 `wr_ready=rd_ready=rst_ni`。任何握手发生时 `rst_ni=1`，因此 `wr_valid=aw_present&w_present&~wr_busy_q`、`rd_valid=rvalid_s1_q`，不会丢请求。若未来 `ready` 依赖 `valid` 或内部 full，当前 1-deep + 2-stage 没有 skid buffer，会丢请求；必须回 S2 重新设计。`microarch.md` §5.6。 | 保持常量 ready；不支持内部等待；变更回 S2。 | resolved | microarchitect |
| GQ-S3-18 | 2-cycle 响应靠什么保证？会不会变成 T+1 或 T+3？ | 写：T `wr_valid` 同周期 → T 沿 `bresp_d1_q`/`bvalid_d1_q`/`wr_busy_q` → T+1 沿 output stage 装载 `bvalid_q` → T+2 BVALID。读：T `araddr_q` → T+1 `rd_valid`/`rdata_s1` → T+1 沿 output stage → T+2 RVALID。`bvalid_d1_q`/`rvalid_s1_q` 是 one-cycle pulse，`next=wr_valid/ar_hs`；busy 覆盖 T→握手。T+1 顶层 B/R 仍为 0，T+3 是下一请求。`timing.md` §3/§4；`fsm.md` §4/§5。 | 固定 T+2；禁止 T+1/T+3；禁止第三级。 | resolved | microarchitect |
| GQ-S3-19 | 任务摘要写 `awready/wready = rst_ni & ~aw_pending & ~w_pending & ~wr_busy`，能字面实现吗？ | 不能字面把两个 pending 都放进两个 READY。若 `awready` 也看 `w_pending`、`wready` 也看 `aw_pending`，AW 先到会使 `wready=0`，W 先到会使 `awready=0`，AW-first/W-first 互相锁死，违反 `F-016`。S2 §8.7 的逐通道方程是权威：`awready = rst_ni & ~aw_pending_q & ~wr_busy_q`，`wready = rst_ni & ~w_pending_q & ~wr_busy_q`。 | 按每通道解释；`awready` 只看自己的 pending；`wready` 只看自己的 pending。 | resolved | microarchitect |
| GQ-S3-20 | `bvalid_d1_q`/`rvalid_s1_q` 是普通 flop 还是 one-cycle pulse？为什么不能 alias 到顶层？ | 它们是 pulse flop：每时钟 `bvalid_d1_q <= wr_valid`、`rvalid_s1_q <= ar_hs`。T 置 1、T+1 沿清 0，因此只在 T+1 为 1。`bvalid`/`rvalid` 必须来自 output-stage `bvalid_q`/`rvalid_q`，在 T+1 沿装载，T+2 才为 1。若 alias，B/R 会提前到 T+1；若 pulse 保持，output stage 会在 T+2 沿再次装载，B/R 延伸到 T+3。`fsm.md` §3/§5；`coding_plan.md` §2.3。 | pulse 只宽 1 拍；output stage 独立；禁止 alias/保持。 | resolved | microarchitect |
| GQ-S3-21 | busy 覆盖范围为什么必须到 B/R 握手，而不是到 T+2？ | `wr_busy_q` 从 T 覆盖到 B 握手，`rd_busy_q` 从 T 覆盖到 R 握手。如果 T+2 B/R 被反压，VALID 保持，busy 必须保持，否则 READY 会在载荷仍未完成时变 1，接受第二个请求，破坏 1 outstanding。`wr_busy_next = wr_valid \| (wr_busy_q & ~b_hs)`，`rd_busy_next = ar_hs \| (rd_busy_q & ~r_hs)`。`fsm.md` §4.4/§5.2；`VH-AXI-09`。 | busy 覆盖到握手；T+1/T+2 READY=0；握手后 T+3 下一请求。 | resolved | microarchitect |
| GQ-S3-22 | 流水线复位要注意什么？会不会出现复位后陈旧 B/R？ | 所有 stage-1/control 和 output-stage 寄存器、`wr_busy_q`/`rd_busy_q`、`araddr_q`、`bvalid_d1_q`/`bvalid_q`、`rvalid_s1_q`/`rvalid_q`、`rdata_q`/`rresp_q`/`bresp_q` 都由 `rst_ni` 异步清 0。`rdata_s1`/`rresp_s1` 是组合 sample，不是 flop。复位期间 `rvalid_s1_q=0`，output stage 不会装载；释放后 `bvalid`/`rvalid` 为 0，READY=1。`fsm.md` §8；`VH-AXI-05`/`VH-AXI-07`。 | 全部流水线/ busy 复位；组合 sample 不 reset；无陈旧 B/R。 | resolved | microarchitect |
| GQ-S3-23 | 2-cycle 响应把每通道吞吐降到 0.333、聚合 0.667，值得吗？ | G1 重新批准 2-cycle 是为了 timing relief：读 mux 从 `araddr_q` 到 `rdata_s1` 有完整 T+1 周期，不再要求 `araddr` 输入同沿到 flop。代价是每通道 0.333、聚合 0.667；反压 `p/(1+2p)`；AW-W skew `1/(skew+3)`。S2 `perf_model.py` 验证 0.333/0.667、延迟 2。 | 接受 G1 固定代价；若吞吐必须更高，回 G1 重新定义延迟契约。 | resolved | microarchitect |
| GQ-S3-24 | read-after-write 对 `STATUS`、W1C、IRQ set 也成立吗？ | AR 沿 T、数据 T+1。T 的写/W1C/IRQ set 在 T 沿更新，T+1 读 mux 看到新状态；T+1 的写/W1C/IRQ set 在 T+1 沿之后更新，T+1 采样为 pre-edge。`STATUS[0]` 用 T+1 的 `CTRL.ENABLE`，`STATUS[1]` 用 T+1 的 `irq_o`。`microarch.md` §10；`VH-AXI-08`。 | 对 `STATUS`/W1C/IRQ set 同样成立；T 可见、T+1 pre-edge。 | resolved | microarchitect |

## 3. 未决项

无。24 个问题全部 resolved；`S3_microarch/manifest.yaml` 的 `open_questions`
为空，`blockers` 为空。没有需要人类在 G2 前裁决的开放问题。

## 4. 因拷问而改变的决议

本轮拷问把以下实现细节显式化，并写入 `microarch.md`/`fsm.md`/`timing.md`/
`coding_plan.md`：

- **接口/寄存器：** 顶层端口、寄存器映射、响应编码、错误优先级保持 G1；新增的
  2-cycle 流水线信号都是内部信号，不改变顶层端口。
- **微架构：**
  - 写通道 5 状态：`W_IDLE`、`W_AW_PENDING`、`W_W_PENDING`、`W_B_DELAY`（T+1）、
    `W_B_PENDING`（T+2）；读通道 3 状态：`R_IDLE`、`R_SAMPLE`（T+1）、
    `R_PENDING`（T+2）。
  - `bvalid_d1_q`/`rvalid_s1_q` 是 one-cycle pulse；`bvalid_q`/`rvalid_q` 是
    output stage；禁止 alias/保持。
  - `wr_busy_q`/`rd_busy_q` 覆盖 T→B/R 握手；T+1/T+2 READY=0，T+3 下一请求。
  - `awready`/`wready` 按每通道 pending 解释，不能两个字面都抑制两个 pending。
  - 读地址 T 捕获 `araddr_q`，T+1 采样 `rdata_s1`/`rresp_s1`，T+2 RVALID。
  - read-after-write at the AR edge：T 写对 T+1 采样可见，T+1 写为 pre-edge。
  - W1C set-priority；per-bit arming；所有流水线/busy 由 `rst_ni` 复位。
- **验证计划：**
  - `F-001`…`F-057` 全部映射到模块和 `VH-*` 钩子；无 orphan。
  - 新增 `VH-AXI-06/07/08/09` 覆盖 T+2、pulse、read-after-write、busy/T+3。
  - 断言/覆盖候选写入 `coding_plan.md` §5，S4 负责 `VF-xxx`/`VC-xxx`。
- **时序：**
  - `araddr_q` → 解码 → 8:1 mux → `rdata_s1` → `rdata_q` 有完整 T+1 周期；
    100 MHz 只是示意，不声称 timing closure。
  - 任何增加第三级或减少一级都会违反 `F-055`/`F-056`，必须回 G1。

## 5. 对 Gate 的影响

G2 审核时必须检查：

1. `microarch.md`/`fsm.md` 是否实现 S2 `architecture.md` §8.2b/§8.6 的 2-cycle
   流水线：写 T→T+1→T+2、读 T→T+1 数据→T+2 输出、`wr_busy_q`/`rd_busy_q`、
   T+3 下一请求。
2. `fsm.md` 是否覆盖同拍 AW+W、AW 先到、W 先到、B/R 反压、复位和非法 flags
   组合；T+1 是否没有 BVALID/RVALID；`bvalid_d1_q`/`rvalid_s1_q` 是否只是
   one-cycle pulse 且不 alias。
3. `microarch.md` 的接口表是否与 G1 端口/位宽/复位值完全一致；`awprot`/`arprot`
   是否只做 lint sink。
4. `microarch.md` §13 的 `F-001`…`F-057` 追踪是否无 orphan；每个钩子是否在
   `coding_plan.md` §5 有定义。
5. `timing.md` 是否记录 `araddr_q`→解码→8:1 mux→`rdata_s1`、W1C/set、
   写响应、B/R output stage、reset；是否明确“无硬频率目标、估算非 STA”。
6. `coding_plan.md` 是否保持 `sync2_ff`/`reset_sync` 两个独立模块、top 命名实例、
   1-deep + 2-stage、无 FIFO/skid buffer；流水线寄存器全部由 `rst_ni` 复位。
7. CDC 结构：`irq_src_i` 只进 `u_irq_sync`，`aresetn` 只进 `u_reset_sync`，
   `rst_ni` 只由 `u_reset_sync` 驱动。
8. 如果 S3 发现需要改接口/寄存器/响应延迟，是否回到 G1；如果改模块边界/CDC
   放置/流水级数，是否回到 S2。
