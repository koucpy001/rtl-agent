# 设计拷问记录：AXI_LITE_REGFILE / S2_arch

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S2_arch` |
| 主持人 | arch-explorer（自我拷问 + 文档化） |
| 参与人 | arch-explorer；输入来自 S0/S1 重新批准的 G1 契约 |
| 日期 | 2026-12-10（G1 2-cycle 修订后重新基线） |
| 依据 | `spec.md`（F-001…F-057）、`regmap.yaml`、`open_questions.md`（D-01…D-28）、`task_brief.md`、`architecture.md`、`perf_model.py` |

## 1. 本轮目标

确认或推翻以下 S2 决定：

- 是否采用方案 B（`axi_lite_slave` + `reg_block` + `sync2_ff` + `reset_sync`）；
- 2-cycle 响应流水线的阶段划分、busy 标志和 read-after-write 采样边界；
- 模块边界、同步器放置、复位策略、吞吐/面积代价；
- W1C/IRQ 放置、buffer 尺寸、formal/TB 策略、风险；
- 什么条件下必须回到 S2。

## 2. 问题与决议

| ID | 问题 | 回答/证据 | 决议 | 状态 | Owner |
|---|---|---|---|---|---|
| GQ-S2-01 | 哪个需求真正驱动结构？2-cycle 延迟还是验证/CDC？ | G1 已把响应固定为 2 cycles、每通道约 3 cycles/事务；`perf_model.py` 显示 A/B/C 吞吐/延迟相同（0.333/0.333/0.667，2-cycle latency）。真正区分方案的是 block-level formal、CDC 结构审查、复用和集成风险。 | 选型以验证/CDC/复用为主，面积次要；方案 B。 | resolved | arch-explorer |
| GQ-S2-02 | 为什么不是 A（单模块）？A 在什么条件下赢？ | A 面积最小（约 199 FF / 320 LUT4），但 AXI 协议、2-cycle 流水线、寄存器、W1C/IRQ 和两条 CDC 全在一个状态空间；block-level formal 没有自然边界，CDC 结构检查要扫描整模块，复用为零。加权分 A=2.50 vs B=4.35。面积单独评分 A 胜。 | 否 A；仅当面积变成硬上限（<320 LUT4 或 <200 FF）且接受单模块 formal 时重新评估。 | resolved | arch-explorer |
| GQ-S2-03 | 为什么不是 C（细粒度拆分）？C 在什么条件下赢？ | 对 8 个寄存器过度拆分：解码→寄存器→响应跨三个模块，读路径多 1 级组合；错误优先级和 read-after-write 需要 decoder/reg_file/response_unit 三方对齐；形式属性约 56 条、验证指数 1.35、面积约 211 FF / 380 LUT4。C 的复用收益要多个寄存器文件共享 decoder/IRQ 才成立。 | 否 C；若 decoder/IRQ 被多实例复用或寄存器增长到 16–32 个以上，重新评估。 | resolved | arch-explorer |
| GQ-S2-04 | 2-cycle 流水线后，模块边界是否清晰？读 mux 放在哪里？ | `reg_block` 拥有读 mux：`rd_addr` 进、`rd_data` 出；`axi_lite_slave` 在 T 捕获 `araddr_q`，T+1 把 `rd_addr=araddr_q` 送给 `reg_block`，并采 `rdata_s1`。路径跨一次模块边界（`araddr_q` → `reg_block` → `rd_data` → `rdata_s1`），但拥有完整一拍；在 `architecture.md` 11.4 明确标为最长路径。 | 读 mux 固定在 `reg_block`；S3 timing.md 记录 `araddr_q`→`rdata_s1`。 | resolved | arch-explorer |
| GQ-S2-05 | 两条 2FF 同步器放 top 还是 reg_block 内部？ | 放 top 的两个命名实例：`u_irq_sync : sync2_ff #(4)`、`u_reset_sync : reset_sync`。`reg_block` 只看到 `irq_sync`（ff2），边沿/arming 在 reg_block。这样结构检查可以写成“`irq_src_i` 只连 `u_irq_sync.d_i`、`aresetn` 只连 `u_reset_sync.arst_ni`”。放 reg_block 内部会把 CDC 埋进功能块，block-level formal 也需要处理异步输入。 | 同步器固定在 top；`reg_block` 只接收同步后数据。 | resolved | arch-explorer |
| GQ-S2-06 | 复位策略是什么？2-cycle 流水线在复位时怎么处理？ | `reset_sync`：两级触发器、`arst_ni=aresetn` 异步清 0、D 端接 1；释放延迟 2 个 `aclk` 沿；`rst_ni` 扇出到所有功能触发器。复位期间 READY=0、B/R=0、载荷=0、`irq_o=0`。**流水线复位**：`araddr_q`、`rvalid_s1_q`、`rdata_q`、`rresp_q`、`rvalid_q`、`bresp_d1_q`、`bvalid_d1_q`、`bresp_q`、`bvalid_q`、`wr_busy_q`、`rd_busy_q` 全部异步清 0；`rdata_s1`/`rresp_s1` 是组合 sample，不是 flop。复位释放后不产生陈旧 B/R。事务中置低：不产生 B/R，AW/W/AR 状态和流水线丢弃，主机释放后重试。 | 固定 `reset_sync` 2FF；流水线全部由 `rst_ni` 复位；不复用 `sync2_ff` 做复位。 | resolved | arch-explorer |
| GQ-S2-07 | 2-cycle 响应如何保证？流水线阶段怎么划分？ | 写：T 较晚 AW/W 握手产生同周期 `wr_*`，T 采 `wr_resp` 到 `bresp_d1_q`；`bvalid_d1_q` 是 **one-cycle pulse flop**，`set at T from wr_valid`，`next=wr_valid` 使其 T+1 沿清 0；T+1 沿 explicit output stage `bresp_q<=bresp_d1_q`、`bvalid_q<=bvalid_d1_q`；T+2 输出 `bvalid`；`wr_busy_q` 覆盖 T 到 B 握手，下一请求不早于 T+3。读：T 采 `araddr_q`；T+1 `rd_valid=rvalid_s1_q` 只在 T+1 为 1、`rd_addr=araddr_q`，`rdata_s1`/`rresp_s1` 是 T+1 stage-1 组合 sample；`rvalid_s1_q` 是 **one-cycle pulse flop**，`set at T from ar_hs`，`next=ar_hs` 使其 T+1 沿清 0；T+1 沿 explicit output stage `rdata_q<=rdata_s1`、`rresp_q<=rresp_s1`、`rvalid_q<=rvalid_s1_q`；T+2 输出 `rvalid`；`rd_busy_q` 覆盖 T 到 R 握手。禁止把 `rvalid_s1_q`/`bvalid_d1_q` 直接别名到输出；若 pulse 保持，会在 T+2 沿再次装载，导致 T+3 重新拉高/延伸；少一级会变成单周期响应，多一级会变成三周期响应，均违反 `F-055`/`F-056`。 | 8.2b/8.6 契约冻结；top formal 证明 T+2 且 pulse 只宽 1 拍；定向测试覆盖 T/T+1/T+2 和 output stage。 | resolved | microarchitect / rtl-designer |
| GQ-S2-08 | W1C/IRQ 放哪里？read-after-write 的可见性怎么保证？ | 全部在 `reg_block`：`irq_set = irq_sync & ~ff2_q`；`irq_status_next = (irq_set & armed) \| (irq_status & ~w1c_clear)`；set 优先。`w1c_clear` 只在 `wr_valid & wr_addr==IRQ_STATUS & wr_strb[0]` 时有效。读数据在 T+1 从 `araddr_q` 采样：T 的写/W1C/IRQ set 在 T 沿更新，T+1 可见；T+1 的写/W1C/IRQ set 在 T+1 沿之后更新，T+1 采样为 pre-edge 旧值。 | W1C/IRQ 固定在 `reg_block`；read-after-write 在 8.6/10.3 冻结。 | resolved | arch-explorer |
| GQ-S2-09 | Buffer 为什么还是 1-deep？2-cycle 流水和 FIFO 有什么区别？ | 同通道 1 outstanding；AW 和 W 可独立先到，所以各需 1 个捕获；B/R 是固定 2-stage 流水，不是事务队列；`reg_block` 每周期都接受（`wr_ready=rd_ready=1`），无等待状态；无突发/多 outstanding。`wr_busy_q`/`rd_busy_q` 覆盖 T 到 B/R 握手，保证下一请求 T+3。FIFO 不会提高吞吐（响应/流水是固定瓶颈），只会增加面积/延迟。 | 1-deep AW/W + 2-stage B/R + busy flags；无 FIFO/skid buffer；多 outstanding/突发时回 S2。 | resolved | arch-explorer |
| GQ-S2-10 | 形式/仿真策略够不够？2-cycle 和 read-after-write 怎么证？ | 分层：`sync2_ff`/`reset_sync` 小 formal；`axi_lite_slave` 约 14 条协议/流水线属性（T+2、no-early response、稳定性、busy、下一请求 T+3、流水线复位、T+1 读采样）；`reg_block` 约 15 条语义属性（含 read-after-write 可见性）；top 约 10 条集成属性（T+2、read-after-write T/T+1、CDC/IRQ）。定向/随机 TB + `model.py` scoreboard（`WRITE_LATENCY=2`、`READ_LATENCY=2`）+ CDC 结构检查。假设只保留主机合规、稳定 VALID/载荷、合法复位序列；不假设掉 T+2/read-after-write 待证性质；S4 审核 formal 假设。 | 采用分层 formal + TB + CDC 结构检查；S4 负责最终假设/深度。 | resolved | verif-planner |
| GQ-S2-11 | 面积估算可信吗？2-cycle 流水加了多少？ | 201 FF / 340 LUT4 是综合前、4-input LUT 等价、±20% 估算；FF 按寄存器 73 + AW/W 捕获 50 + B/R 输出 38 + 2-cycle stage-1/control 18 + IRQ 18 + reset 2 = 199，B 取 201。stage-1/control 18 FF 包括 `araddr_q` 12、`rvalid_s1_q` 1、`rd_busy_q` 1、`bresp_d1_q` 2、`bvalid_d1_q` 1、`wr_busy_q` 1；`rdata_s1`/`rresp_s1` 是组合 sample，不是 flop；output-stage 38 FF 是既有 B/R 输出寄存器，已含在 181 基线。B 相对 A 约 +1.0% FF、+6.25% LUT4；综合可能展平边界，差异可能更小。若 S5 综合超估算 20%，记录并评估回 A/C。 | 面积作为预算而非硬约束；S5 综合报告复核。 | resolved | arch-explorer / rtl-designer |
| GQ-S2-12 | 什么条件下必须回到 S2？ | 硬频率目标导致 `araddr_q`→解码→8:1 mux→`rdata_s1` 不能在一拍内收敛；多 outstanding/突发/ID；寄存器增长到 16–32 个以上；面积硬上限（<320 LUT4 或 <200 FF）；工具链不支持分层/属性；`irq_src_i` 变成需要位间一致性的总线；G1 契约再次变化。 | 触发条件写入 `decision.md` 第 6 节；G2 评审检查。 | resolved | arch-explorer |
| GQ-S2-13 | 2-cycle 响应把每通道吞吐定为 0.333、聚合 0.667；这个吞吐损失值得吗？ | G1 重新批准了 2-cycle 契约，目的就是 timing relief：读 mux 从 `araddr_q` 到 `rdata_s1` 获得完整一拍，不再要求 `araddr` 输入同沿到 flop。代价是每通道 0.333、聚合 0.667；反压下每通道 `p/(1+2p)`；AW-W skew 主机受限 `1/(skew+3)`。模型验证 0.333/0.667、延迟 2。 | 接受 G1 的固定代价；若吞吐必须回到更高值，需回到 G1 重新定义响应延迟契约。 | resolved | arch-explorer |
| GQ-S2-14 | 错误优先级放在哪里？拆模块后会不会 DECERR/SLVERR 不一致？ | 全部在 `reg_block` 的单一地址解码器：先判非对齐/未映射 → DECERR；再判 RO 写 → SLVERR；否则 OKAY。`axi_lite_slave` 只捕获 `wr_resp`（T）/`rd_resp`（T+1），不重新解码。这样 `F-027` 只在一个模块内实现和证明。 | 解码/响应固定在 `reg_block`；slave 不做地址判断。 | resolved | arch-explorer |
| GQ-S2-15 | 2-cycle 延迟 vs timing relief：具体改善了哪条路径？ | 旧契约要求 `araddr` 输入 → 解码 → 8:1 mux → `rdata_q` 在同一拍内完成；新设计在 AR T 捕获 `araddr_q`，T+1 才采 `rdata` 到 stage-1 组合 sample `rdata_s1`，因此 `araddr_q` → 解码 → 8:1 mux → `rdata_s1` 有完整一拍。代价是 +18 个 stage-1/control FF（output-stage 38 FF 是既有 B/R 输出寄存器，已含在 181 基线）、每通道吞吐 0.333、聚合 0.667。 | 接受 B 的 2-cycle 流水；若完整一拍仍不够，加第三级会变成三周期响应，必须回 G1。 | resolved | arch-explorer |
| GQ-S2-16 | read-after-write 流水线：读数据到底在哪一拍采样？T/T+1 写分别可见吗？ | AR 沿 T 捕获 `araddr_q`；`rvalid_s1_q` 是 **one-cycle pulse flop**，T 置 1、T+1 沿清 0，所以 `rd_valid=rvalid_s1_q` 只在 T+1 为 1、`rd_addr=araddr_q`；T+1 从当前寄存器状态采样 `rd_data` 到 stage-1 组合 sample `rdata_s1`；T+1 沿 explicit output flop 装载 `rdata_q<=rdata_s1`、`rvalid_q<=rvalid_s1_q`；T+2 输出 RVALID。T 的写副作用在 T 沿更新，T+1 采样可见；T+1 的写副作用在 T+1 沿之后更新，T+1 采样为 pre-edge 旧值。W1C/IRQ set 同理。 | 8.2b/8.6/10.3 冻结；formal/TB 同时检查 T 可见、T+1 pre-edge、T+2 RVALID、pulse 只宽 1 拍。 | resolved | arch-explorer / verif |
| GQ-S2-17 | 复位发生在流水线中间怎么办？ | `aresetn` 异步拉低 `rst_ni`；所有 stage-1/control 和 output 寄存器、busy 标志、AW/W 捕获、IRQ 状态全部异步清 0；`rdata_s1`/`rresp_s1` 是组合 sample，不是 flop；内部复位期间 READY=0、B/R=0、载荷=0；释放后空闲 READY=1，不产生陈旧响应。 | 流水线复位写入 8.2b/8.7/9.2；formal + 定向事务中复位测试。 | resolved | arch-explorer / rtl-designer |
| GQ-S2-18 | 为什么仍然 1 outstanding、1-deep 捕获，而不是用 FIFO 填满 2-cycle 延迟？ | `F-015`/`F-057` 固定同通道 1 outstanding；2-stage 流水是固定延迟，不是排队；1-deep AW/W 捕获足够覆盖 AW/W 独立到达；`wr_busy_q`/`rd_busy_q` 阻止第二个同通道请求早于 T+3。FIFO 不会提高服务率（每通道 1/3），只会增加面积和验证复杂度。 | 保持 1-deep + 2-stage；若未来允许多 outstanding，回 S2 重新评估 FIFO/skid buffer。 | resolved | arch-explorer |

## 3. 未决项

无。18 个问题全部 resolved；`manifest.yaml` 的 `open_questions` 为空，
`blockers` 为空。没有需要人类在 S2 前裁决的开放问题。

## 4. 因拷问而改变的决议

本轮拷问主要确认了以下决定，并在文档中显式化：

- **需求：** G1 重新批准 2-cycle 响应、read-after-write at the AR edge、每通道约
  3 cycles/事务；吞吐为每通道 0.333、聚合 0.667，是 timing relief 的固定代价。
- **接口/寄存器：** 顶层端口、寄存器映射、响应编码、错误优先级保持 G1；内部
  读接口从同周期改为 T+1（`rd_addr=araddr_q`），写接口仍在 T。
- **架构/微架构：**
  - 读 mux 固定在 `reg_block`，输入 `araddr_q`，输出 `rdata_s1`/`rresp_s1`
    作为 T+1 stage-1 **组合 sample**（不是 flop）；
  - 写响应 2 级：`bresp_d1_q`/`bvalid_d1_q`（T）→ T+1 沿 explicit output stage
    `bresp_q<=bresp_d1_q`、`bvalid_q<=bvalid_d1_q` → BVALID T+2；禁止别名；
  - 读流水：`araddr_q`（T）→ `rdata_s1`/`rresp_s1`（T+1 stage-1 组合 sample）
    → T+1 沿 explicit output stage `rdata_q<=rdata_s1`、`rresp_q<=rresp_s1`、
    `rvalid_q<=rvalid_s1_q` → RVALID T+2；禁止把 `rvalid_s1_q` 直接接到 `rvalid`；
  - `wr_busy_q`/`rd_busy_q` 覆盖 T 到 B/R 握手，下一请求不早于 T+3；
  - 所有 stage-1/control 和 output flops 由 `rst_ni` 异步复位；
    `rdata_s1`/`rresp_s1` 是组合 sample，不需要 reset；
  - 2FF 同步器固定在 top 的命名实例，不埋进 `reg_block`；
  - `reset_sync` 与 `sync2_ff` 保持两个模块，不复用；
  - 1-deep AW/W + 2-stage B/R，无 FIFO/skid buffer；
  - 错误解码集中在 `reg_block`。
- **验证计划：** 采用 block-level formal（slave/reg_block）+ top 集成 formal +
  定向/随机 TB + CDC 结构检查；S4 负责形式假设/深度和 must-pass 映射。formal/SVA
  必须检查 T+2、no-early response、稳定性、pipeline reset、read-after-write
  T/T+1、下一请求 T+3。

## 5. 对 Gate 的影响

G2 审核时必须检查：

1. `architecture.md` 的模块边界、接口表、2-cycle 流水线阶段、CDC 放置是否与
   G1 一致；
2. S3 `microarch.md`/`fsm.md` 是否实现 8.2b/8.6 的 2-cycle 流水线契约：
   写 T→T+1→T+2、读 T→T+1 数据→T+2 输出、`wr_busy_q`/`rd_busy_q`、T+3 下一请求；
3. S3 `timing.md` 是否记录 `araddr_q`→解码→8:1 mux→`rdata_s1`、写字节合并→
   寄存器 D、W1C/set→`IRQ_STATUS` D、写响应→`bresp_d1_q`；
4. S3 `coding_plan.md` 是否保持 `sync2_ff`/`reset_sync` 两个独立模块和 top
   命名实例；流水线寄存器全部由 `rst_ni` 复位；
5. S4 `formal.yaml` 是否覆盖本文件 GQ-S2-07/08/10/15/16/17 的属性，且假设
   不过强（尤其不得弱化 T+2、read-after-write T/T+1）；
6. 如果 S3 发现需要改接口/寄存器/响应延迟，是否回到 G1；如果改模块边界/CDC
   放置，是否回到 S2。

当前没有缺失证据；S2 的输出（architecture/decision/grill/perf model selftest）
已足以进入 S3。
