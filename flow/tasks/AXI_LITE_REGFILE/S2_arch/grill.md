# 设计拷问记录：AXI_LITE_REGFILE / S2_arch

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S2_arch` |
| 主持人 | arch-explorer（自我拷问 + 文档化） |
| 参与人 | arch-explorer；输入来自 S0/S1 冻结契约 |
| 日期 | 2026-12-10 |
| 依据 | `spec.md`、`regmap.yaml`、`open_questions.md`、`task_brief.md`、`architecture.md`、`perf_model.py` |

## 1. 本轮目标

确认或推翻以下 S2 决定：

- 是否采用方案 B（`axi_lite_slave` + `reg_block` + `sync2_ff` + `reset_sync`）；
- 模块边界、同步器放置、复位策略、响应时序契约；
- W1C/IRQ 放置、buffer 尺寸、formal/TB 策略、面积/风险；
- 什么条件下必须回到 S2。

## 2. 问题与决议

| ID | 问题 | 回答/证据 | 决议 | 状态 | Owner |
|---|---|---|---|---|---|
| GQ-S2-01 | 哪个需求真正驱动结构？吞吐/延迟还是验证/CDC？ | G1 已把响应固定为 1 cycle、每通道 2 cycle 服务率；`perf_model.py` 显示 A/B/C 吞吐/延迟相同。真正区分方案的是 block-level formal、CDC 结构审查、复用和集成风险。 | 选型以验证/CDC/复用为主，面积次要；方案 B。 | resolved | arch-explorer |
| GQ-S2-02 | 为什么不是 A（单模块）？A 在什么条件下赢？ | A 面积最小（约 181 FF / 300 LUT4），但 AXI 协议、寄存器、W1C/IRQ 和两条 CDC 全在一个状态空间；block-level formal 没有自然边界，CDC 结构检查要扫描整模块，复用为零。加权分 A=2.50 vs B=4.35。面积单独评分 A 胜。 | 否 A；仅当面积变成硬上限（<300 LUT4 或 <180 FF）且接受单模块 formal 时重新评估。 | resolved | arch-explorer |
| GQ-S2-03 | 为什么不是 C（细粒度拆分）？C 在什么条件下赢？ | 对 8 个寄存器过度拆分：解码→寄存器→响应跨三个模块，读路径多 1 级组合；错误优先级和 read-before-write 需要 decoder/reg_file/response_unit 三方对齐；形式属性约 52 条、验证指数 1.35。C 的复用收益要多个寄存器文件共享 decoder/IRQ 才成立。 | 否 C；若 decoder/IRQ 被多实例复用或寄存器增长到 16–32 个以上，重新评估。 | resolved | arch-explorer |
| GQ-S2-04 | 模块边界是否清晰？读 mux 放在哪里？ | `reg_block` 拥有读 mux：`rd_addr` 进、`rd_data` 出；`axi_lite_slave` 只捕获。路径跨一次模块边界（`rd_addr` → `reg_block` → `rd_data` → `rdata_q`），在 `architecture.md` 11.4 明确标为最长路径。把读 mux 放 slave 会把寄存器语义拉进协议模块；再拆 decoder/reg_file 会把路径拆成两段组合，增加集成 formal。 | 读 mux 固定在 `reg_block`；S3 timing.md 记录跨边界路径。 | resolved | arch-explorer |
| GQ-S2-05 | 两条 2FF 同步器放 top 还是 reg_block 内部？ | 放 top 的两个命名实例：`u_irq_sync : sync2_ff #(4)`、`u_reset_sync : reset_sync`。`reg_block` 只看到 `irq_sync`（ff2），边沿/arming 在 reg_block。这样结构检查可以写成“`irq_src_i` 只连 `u_irq_sync.d_i`、`aresetn` 只连 `u_reset_sync.arst_ni`”。放 reg_block 内部会把 CDC 埋进功能块，block-level formal 也需要处理异步输入。 | 同步器固定在 top；`reg_block` 只接收同步后数据。 | resolved | arch-explorer |
| GQ-S2-06 | 复位策略是什么？`aresetn` 事务中置低怎么办？ | `reset_sync`：两级触发器、`arst_ni=aresetn` 异步清 0、D 端接 1；释放延迟 2 个 `aclk` 沿；`rst_ni` 扇出到所有功能触发器。复位期间 READY=0、B/R=0、载荷=0、`irq_o=0`。事务中置低：不产生 B/R，AW/W/AR 状态丢弃，寄存器副作用被复位值覆盖，主机释放后重试。 | 固定 `reset_sync` 2FF；不复用 `sync2_ff` 做复位（语义不同）。 | resolved | arch-explorer |
| GQ-S2-07 | 拆成两个模块后，如何保证固定 1-cycle 响应？ | 内部请求必须与 AXI 较晚握手同周期：`wr_valid` 在较晚 AW/W 握手沿所在周期为 1，`wr_addr`/`wr_data`/`wr_strb` 组合选择输入或捕获值；`reg_block` 同沿写，`wr_resp` 同周期组合有效；`axi_lite_slave` 同沿采 `bresp`，下一周期置 `bvalid`。读：`rd_valid` 在 AR 沿为 1，`rd_data` 组合产生并同沿采进 `rdata_q`，下一周期置 `rvalid`。若 S3 改成寄存请求，延迟变 2 cycles，违反 `F-017`。 | 8.6 契约冻结；top formal 证明固定延迟；定向测试覆盖同沿/先到。 | resolved | microarchitect / rtl-designer |
| GQ-S2-08 | W1C/IRQ 放哪里？同沿 set/clear 如何仲裁？ | 全部在 `reg_block`：`irq_set = irq_sync & ~ff2_q`；`irq_status_next = (irq_set & armed) \| (irq_status & ~w1c_clear)`；set 优先。`w1c_clear` 只在 `wr_valid & wr_addr==IRQ_STATUS & wr_strb[0]` 时有效。`IRQ_ENABLE` 只参与 `irq_o`，不参与置位/清除。`irq_o` 组合输出。 | W1C/IRQ 固定在 `reg_block`；不在 slave/top 做。 | resolved | arch-explorer |
| GQ-S2-09 | Buffer 为什么是 1-deep？为什么没有 FIFO？ | 同通道 1 outstanding；AW 和 W 可独立先到，所以各需 1 个捕获；B/R 各 1 个保持；`reg_block` 每周期都接受（`wr_ready=rd_ready=1`），无等待状态；无突发/多 outstanding。FIFO 不会提高吞吐（响应通道是瓶颈），只会增加面积/延迟。 | 1-deep AW/W/B/R；无 FIFO/skid buffer；多 outstanding/突发时回 S2。 | resolved | arch-explorer |
| GQ-S2-10 | 形式/仿真策略够不够？形式假设会不会掩盖 bug？ | 分层：`sync2_ff`/`reset_sync` 小 formal；`axi_lite_slave` 约 11 条协议属性；`reg_block` 约 15 条语义属性；top 约 8 条集成属性；定向/随机 TB + `model.py` scoreboard + CDC 结构检查。假设只保留主机合规、稳定 VALID/载荷、合法复位序列；不假设掉待证性质；S4 审核 formal 假设。 | 采用分层 formal + TB + CDC 结构检查；S4 负责最终假设/深度。 | resolved | verif-planner |
| GQ-S2-11 | 面积估算可信吗？估错怎么办？ | 183 FF / 320 LUT4 是综合前、4-input LUT 等价、±20% 估算；FF 按寄存器/捕获/响应/IRQ 分类逐项计数，LUT 按读 mux/写合并/解码/控制估算。B 相对 A 约 +1.1% FF、+6.7% LUT4；综合可能展平边界，差异可能更小。若 S5 综合超估算 20%，记录并评估回 A/C。 | 面积作为预算而非硬约束；S5 综合报告复核。 | resolved | arch-explorer / rtl-designer |
| GQ-S2-12 | 什么条件下必须回到 S2？ | 硬频率目标导致读路径不能 1 cycle；多 outstanding/突发/ID；寄存器增长到 16–32 个以上；面积硬上限；工具链不支持分层/属性；`irq_src_i` 变成需要位间一致性的总线；G1 契约变化。 | 触发条件写入 `decision.md` 第 6 节；G2 评审检查。 | resolved | arch-explorer |
| GQ-S2-13 | 性能表写“每 2 周期 1 次写”，但 AW/W skew 大会不会打脸？ | 2-cycle 是**从设备服务率**，前提是 AW 和 W 对同一事务都尽早可用。若主机固定 AW-W skew 且等 B 后才发下一笔，主机受限吞吐是 `1/(skew+2)`；`perf_model.py` 验证 skew 0/1/4 → 0.500/0.333/0.167。这是主机行为，不是从设备违约；S1 性能表已按背靠背定义。 | 在 11.1 明确区分服务率与主机受限吞吐；不改变 2-cycle 服务率声明。 | resolved | arch-explorer |
| GQ-S2-14 | 错误优先级放在哪里？拆模块后会不会 DECERR/SLVERR 不一致？ | 全部在 `reg_block` 的单一地址解码器：先判非对齐/未映射 → DECERR；再判 RO 写 → SLVERR；否则 OKAY。`axi_lite_slave` 只捕获 `wr_resp`/`rd_resp`，不重新解码。这样 `F-027` 只在一个模块内实现和证明。 | 解码/响应固定在 `reg_block`；slave 不做地址判断。 | resolved | arch-explorer |

## 3. 未决项

无。14 个问题全部 resolved；`manifest.yaml` 的 `open_questions` 为空，
`blockers` 为空。没有需要人类在 S2 前裁决的开放问题。

## 4. 因拷问而改变的决议

本轮拷问主要确认了以下决定，并在文档中显式化：

- **需求：** 确认吞吐/延迟不是选型驱动力；验证/CDC/复用是主判据。
- **接口/寄存器：** 无变化；顶层端口、寄存器映射、响应编码、错误优先级保持 G1。
- **架构/微架构：**
  - 读 mux 固定在 `reg_block`，不拆 decoder/reg_file；
  - 2FF 同步器固定在 top 的命名实例，不埋进 `reg_block`；
  - `reset_sync` 与 `sync2_ff` 保持两个模块，不复用；
  - 内部 `wr_valid`/`rd_valid` 明确为同周期组合请求，不是寄存脉冲；
  - 1-deep AW/W/B/R，无 FIFO/skid buffer；
  - 错误解码集中在 `reg_block`。
- **验证计划：** 采用 block-level formal（slave/reg_block）+ top 集成 formal +
  定向/随机 TB + CDC 结构检查；S4 负责形式假设/深度和 must-pass 映射。

## 5. 对 Gate 的影响

G2 审核时必须检查：

1. `architecture.md` 的模块边界、接口表、CDC 放置是否与 G1 一致；
2. S3 `microarch.md`/`fsm.md` 是否实现 8.6 的同周期请求/读数据契约；
3. S3 `timing.md` 是否记录读路径（`araddr` → 解码 → 8:1 mux → `rdata_q`）
   和写/W1C 路径；
4. S3 `coding_plan.md` 是否保持 `sync2_ff`/`reset_sync` 两个独立模块和 top
   命名实例；
5. S4 `formal.yaml` 是否覆盖本文件 GQ-S2-07/08/10 的属性，且假设不过强；
6. 如果 S3 发现需要改接口/寄存器/响应策略，是否回到 G1；如果改模块边界/CDC
   放置，是否回到 S2。

当前没有缺失证据；S2 的输出（architecture/decision/grill/perf model selftest）
已足以进入 S3。
