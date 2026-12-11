# 架构决策：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S2_arch` |
| Owner | `arch-explorer` |
| Status | Ready for review |
| Decision | 选择方案 B：`axi_lite_slave` + `reg_block` + `sync2_ff` + `reset_sync` + top，采用固定 2-cycle 响应流水线 |
| Evidence | `architecture.md`、`perf_model.py`、`evidence/perf_model_selftest.log`、`grill.md` |

---

## 1. 决策

选择 **方案 B：协议/功能分离 + 可复用同步单元 + 固定 2-cycle 流水线**。

- `axi_lite_slave` 负责 AXI4-Lite 五通道握手、AW/W 独立捕获、2-stage 写响应
  流水线、2-stage 读流水线、reset/READY gating 和 `wr_busy_q`/`rd_busy_q`。
- `reg_block` 负责地址解码、寄存器状态、读 mux、写副作用、W1C、IRQ 边沿/
  arming 和组合 `irq_o`。
- `sync2_ff #(WIDTH=4)` 是唯一的 IRQ 2FF 数据同步器；`reset_sync` 是唯一的
  复位释放 2FF 同步器。
- top 只做端口和连线，不含功能逻辑。

该选择在重新批准的 G1 契约内实现，不改变任何 `F-xxx` 需求、寄存器映射、响应
编码或错误优先级。G1 新契约：写副作用 T、`bvalid` T+2；读地址 T、数据 T+1、
`rvalid` T+2；同沿读写为 read-after-write at the AR edge；每通道约 3 cycles/事务。

---

## 2. 备选方案

| 方案 | 结构 | 吞吐 | 延迟 | 面积（FF/LUT4，估算） | 风险 | 为什么没选 |
|---|---|---|---:|---:|---|---|
| A | 单模块 `axi_lite_regfile`，所有功能内联，含 2-cycle 流水线 | 0.333 W/cycle、0.333 R/cycle、聚合 0.667 | 2 cycles | 199 / 320 | 中 | 面积最小，但 AXI 协议、2-cycle 流水线、寄存器、W1C/IRQ 和两条 CDC 全耦合；block-level formal 和 CDC 结构检查更困难；复用为零 |
| **B** | **`axi_lite_slave` + `reg_block` + `sync2_ff` + `reset_sync` + top** | **0.333 W/cycle、0.333 R/cycle、聚合 0.667** | **2 cycles** | **201 / 340** | **低-中** | **选中：验证/形式边界清晰，CDC 可审查性最高，2-cycle 流水线隔离，读 mux 获得完整一拍，面积代价小** |
| C | 细粒度拆出 decoder / reg_file / irq_block / response_unit | 0.333 W/cycle、0.333 R/cycle、聚合 0.667 | 2 cycles | 211 / 380 | 中 | 对 8 寄存器过度拆分；解码→寄存器→响应跨模块组合路径，错误优先级和 read-after-write 需要三方对齐；集成 formal 成本高 |

吞吐/延迟三案相同，因为 G1 已冻结固定 2-cycle 响应和每通道约 3 cycles/事务。
差异在验证/形式成本、CDC 可审查性、复用和面积。

---

## 3. 量化依据

### 3.1 工作负载

- W1：1W + 1R 并发、背靠背、`bready=rready=1`；峰值聚合约 0.667 txn/cycle。
- W2/W3：只写/只读背靠背；每通道 0.333 txn/cycle。
- W4：B/R 随机反压，概率 `p`；每通道吞吐 `p/(1+2p)`。
- W5：AR 沿 T、数据采样 T+1；T 写可见、T+1 写 pre-edge。
- W6：AW 先到 / W 先到 / 同沿；固定 AW-W skew 的主机受限吞吐 `1/(skew+3)`。

所有方案使用同一工作负载和假设；详见 `architecture.md` 第 3 节。

### 3.2 模型结果

`perf_model.py` 自检（`python3 flow/tasks/AXI_LITE_REGFILE/S2_arch/perf_model.py`）
8 个测试通过：

- 1000 笔背靠背写：吞吐 0.333 writes/cycle，延迟 2 cycles，AW/W pending
  最大深度 1。
- 1000 笔背靠背读：吞吐 0.333 reads/cycle，延迟 2 cycles。
- 1W+1R 并发：聚合 0.667 txn/cycle。
- 反压 `p=0.2/0.5/0.8`：模拟吞吐与 `p/(1+2p)` 手算一致（±0.02）。
- AW-W skew 0/1/4：`1/(skew+3)` = 0.333/0.250/0.143。
- 面积顺序：A < B < C；B 相对 A 的 LUT4 开销 <15%，C >15%。
- 评分条件：基线 B 胜；面积单独 A 胜；复用单独 C 胜。
- 时序常量：`WRITE_LATENCY=2`、`READ_LATENCY=2`、`TXN_CYCLES=3`、
  `AGGREGATE_THROUGHPUT=2/3`。

日志：`evidence/perf_model_selftest.log`。

### 3.3 面积/FF 估算

B 的 199 FF 基线：

| 类别 | FF | 说明 |
|---|---:|---|
| 寄存器状态（`SCRATCH`、`SCRATCH2`、`CTRL.ENABLE`、`IRQ_STATUS`、`IRQ_ENABLE`） | 73 | 与 G1 寄存器映射一致 |
| AW/W 捕获 | 50 | `awaddr_q` 12 + `wdata_q` 32 + `wstrb_q` 4 + `aw_pending` 1 + `w_pending` 1 |
| B/R 输出级 | 38 | `rdata_q` 32 + `rresp_q` 2 + `rvalid_q` 1 + `bresp_q` 2 + `bvalid_q` 1；explicit output flops，已含在 181 基线 |
| 2-cycle stage-1/control | 18 | `araddr_q` 12 + `rvalid_s1_q` 1 + `rd_busy_q` 1 + `bresp_d1_q` 2 + `bvalid_d1_q` 1 + `wr_busy_q` 1；`rdata_s1`/`rresp_s1` 是组合 sample，不计 FF |
| IRQ 状态（`ff2_q`、`armed`、`arm_count`） | 10 | 4 + 4 + 2 |
| IRQ 2FF | 8 | 2 级 × 4 bit |
| `reset_sync` | 2 | 2FF reset synchronizer |
| **合计** | **199** | B 取 201（+2 接口余量）；±20% |

LUT4 约 340（A 约 320，C 约 380）；2-cycle 流水线控制/布线约 +20 LUT4。估算为
综合前、4-input LUT 等价、±20%；综合可能展平模块边界，实际差异可能更小。

### 3.4 加权评分

权重：验证/形式 30%、CDC 20%、面积 15%、复用 15%、集成风险 20%。

| 方案 | 验证 | CDC | 面积 | 复用 | 风险 | 加权分 |
|---|---:|---:|---:|---:|---:|---:|
| A | 2 | 2 | 5 | 1 | 3 | 2.50 |
| **B** | **5** | **5** | **3** | **4** | **4** | **4.35** |
| C | 3 | 4 | 2 | 5 | 2 | 3.15 |

敏感性：面积单独 → A；复用单独 → C；验证/CDC 单独 → B。当前任务没有硬面积
目标，且 DoD 明确要求 2-cycle/read-after-write formal 证据，因此 B 的加权优势
直接对应验收需求。

---

## 4. 后果

### 4.1 正面

- AXI 协议/2-cycle 流水线和寄存器/IRQ 语义可以分别做 block-level formal；反例
  定位更快。
- 2-cycle 读流水把 `araddr_q` → 解码 → 8:1 mux → `rdata_s1` 放在完整一拍内，
  降低组合路径压力；这是本轮 G1 修订的主要 timing relief。
- 两条 CDC 路径是两个命名实例，结构检查可以写成明确规则；满足 task brief 的
  CDC 证据要求。
- `sync2_ff`、`reset_sync`、`axi_lite_slave` 可复用；后续任务不必重写同步单元。
- 内部接口把 2-cycle 流水线阶段显式化；S3/S5 不容易把 T+2 响应实现成 T+1/T+3。
- 面积代价小（相对 A 约 +1.0% FF、+6.25% LUT4，综合前估算）。

### 4.2 负面/代价

- G1 新契约把每通道吞吐定为 0.333/cycle，1W+1R 聚合为 0.667 txn/cycle；
  这是为 timing relief 接受的固定代价。
- 多出内部 `wr_*`/`rd_*` 接口、2-stage 流水线和 top 集成验证。
- 流水线阶段数、`wr_busy_q`/`rd_busy_q` 覆盖范围、T+1 读数据采样沿、explicit
  output stage 是主要实现风险；必须用 formal + 定向测试锁定。
- `rvalid_s1_q`/`bvalid_d1_q` 是 **one-cycle pulse flops**：T 置 1，`next =
  ar_hs`/`wr_valid` 使其在 T+1 沿清 0，不保持。output stage 在 T+1 沿装载它们，
  所以 RVALID/BVALID 只在 T+2 为 1；若保持，会在 T+2 沿再次装载，导致 T+3
  重新拉高/延伸。
- 读 mux 关键路径仍跨 `axi_lite_slave`/`reg_block` 边界（`araddr_q` → `reg_block`
  → `rd_data` → `rdata_s1` stage-1 sample → `rdata_q` output flop）；S3 必须在
  timing.md 中记录。
- 比 A 多 2 个 FF、约 20 LUT4（估算）；若面积变成硬约束，A 可能重新胜出。
- 2-cycle 流水新增 18 个 stage-1/control FF；output-stage 38 FF 是既有 B/R 输出
  寄存器，已含在 181 基线。`rdata_s1`/`rresp_s1` 是组合 sample，不是 flop；
  不得把 `rvalid_s1_q`/`bvalid_d1_q` 直接别名到输出，也不得让 pulse 保持。

---

## 5. 风险与缓解

| 风险 | 影响 | 缓解 | Owner |
|---|---|---|---|
| 写响应流水线少一级/多一级 | `bvalid` 变 T+1 或 T+3，违反 `F-056` | `architecture.md` 8.2b/8.6 契约；top formal T+2；定向时序测试 | microarchitect / rtl-designer |
| 读数据采样沿错误（T 或 T+2，而非 T+1） | read-after-write 失败或 `rvalid` 偏移 | 8.6 契约；formal T/T+1 可见性；定向 read-after-write 测试 | rtl-designer / verif |
| 流水线寄存器未复位 | 复位后出现陈旧 B/R/数据 | `rst_ni` 异步复位所有 stage/busy 寄存器；formal + 事务中复位测试 | rtl-designer / verif |
| `wr_busy_q`/`rd_busy_q` 覆盖不完整 | 同通道第二个请求被过早接受，出现 2 outstanding | busy 从 T 覆盖到 B/R 握手；formal 下一请求不早于 T+3 | rtl-designer / verif |
| 读 mux 在完整一拍内仍不能收敛 | 需要第三级，读延迟变 3 cycles，违反 `F-055` | 无硬频率目标；若出现目标，回 S2/G1；S3 timing.md 记录 `araddr_q`→`rdata_s1` | arch-explorer / microarchitect |
| `irq_src_i` 旁路/增加第三级 | CDC/IRQ 语义错误 | 结构检查 + top formal + code review | rtl-designer / signoff |
| 误用 `sync2_ff` 做复位同步 | 释放时序错误 | 独立 `reset_sync`；契约评审 | rtl-designer |
| IRQ arming 边界漏测 | 漏中断/多中断 | block formal + `model.py` 对比 + 定向 IRQ 测试 | verif |
| 形式假设过强 | 掩盖 bug | S4 假设评审；CDC 按异步输入；2-cycle 属性不弱化 | verif-planner |
| 面积估算偏差 >20% | 选型依据减弱 | S5 综合报告；超 20% 评估回 A/C | rtl-designer / signoff |

---

## 6. 重评估条件

以下任一条件出现时，必须回到 S2 重新选型：

1. 出现硬频率目标，且 `araddr_q → 解码 → 8:1 mux → rdata_s1` 在完整一拍内不能
   收敛。增加第三级读流水会把读延迟变成 3 cycles，违反 `F-055`，必须先回 G1。
2. 需求增加多 outstanding、突发、ID、QoS，或需要接受同通道第二个请求；需要
   FIFO/skid buffer，当前 1-deep 捕获 + 2-stage 固定流水不再够。
3. 寄存器数量增长到 16–32 个以上，或同一 decoder/IRQ 要被多个块复用；方案 C
   可能胜出。
4. 面积变成硬上限（例如 <320 LUT4 或 <200 FF）；方案 A 可能胜出。
5. 工具链无法支持多模块/参数化/`ASYNC_REG`，或形式工具无法做分层证明；需要
   重新评估分区。
6. `irq_src_i` 从 4-bit 逐 bit level 变成需要位间一致性的总线，或增加新的异步
   输入；CDC 结构和验证成本需要重算。
7. G1 契约再次变化（端口、寄存器映射、响应延迟、read-after-write、W1C/IRQ
   语义）；S2 结论自动失效，按新 G1 重新评估。

---

## 7. 证据索引

| 证据 | 路径 | 证明什么 |
|---|---|---|
| 架构探索 | `architecture.md` | 三方案结构、量化比较、选定架构、2-cycle 流水线、接口/CDC/性能/验证/风险 |
| 性能/资源模型 | `perf_model.py` | 2-cycle 吞吐/延迟/反压/skew/面积/评分可执行模型 |
| 模型自检日志 | `evidence/perf_model_selftest.log` | 8 个测试通过（T+2 常量、吞吐、延迟、反压、skew、面积顺序、评分条件） |
| 设计拷问 | `grill.md` | 18 个 S2 问题全部 resolved，覆盖 2-cycle 延迟 vs timing relief、read-after-write、吞吐损失、流水线复位、buffer/outstanding、选项/边界/CDC/formal/面积/风险 |
| G1 契约 | `../S1_spec/spec.md`、`../S1_spec/regmap.yaml` | 接口/寄存器/2-cycle/read-after-write 语义来源 |
| G1 决策 | `../S1_spec/open_questions.md` | D-01…D-28 |
| S0 约束 | `../S0_intake/task_brief.md` | 范围、语言、CDC/DoD |
