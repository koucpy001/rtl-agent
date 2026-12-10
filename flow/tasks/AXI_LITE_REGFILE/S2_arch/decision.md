# 架构决策：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S2_arch` |
| Owner | `arch-explorer` |
| Status | Ready for review |
| Decision | 选择方案 B：`axi_lite_slave` + `reg_block` + `sync2_ff` + `reset_sync` + top |
| Evidence | `architecture.md`、`perf_model.py`、`evidence/perf_model_selftest.log`、`grill.md` |

---

## 1. 决策

选择 **方案 B：协议/功能分离 + 可复用同步单元**。

- `axi_lite_slave` 负责 AXI4-Lite 五通道握手、AW/W 独立捕获、B/R 响应、
  reset/READY gating，并产生与较晚 AW/W 握手同周期的 `wr_*` 请求。
- `reg_block` 负责地址解码、寄存器状态、读 mux、写副作用、W1C、IRQ 边沿/
  arming 和组合 `irq_o`。
- `sync2_ff #(WIDTH=4)` 是唯一的 IRQ 2FF 数据同步器；`reset_sync` 是唯一的
  复位释放 2FF 同步器。
- top 只做端口和连线，不含功能逻辑。

该选择在 G1 冻结的接口内实现，不改变任何 `F-xxx` 需求、寄存器映射、响应编码
或错误优先级。

---

## 2. 备选方案

| 方案 | 结构 | 吞吐 | 延迟 | 面积（FF/LUT4，估算） | 风险 | 为什么没选 |
|---|---|---|---:|---:|---|---|
| A | 单模块 `axi_lite_regfile`，所有功能内联 | 0.5 W/cycle、0.5 R/cycle、聚合 1.0 | 1 cycle | 181 / 300 | 中 | 面积最小，但 AXI 协议、寄存器、W1C/IRQ 和两条 CDC 全耦合；block-level formal 和 CDC 结构检查更困难；复用为零 |
| **B** | **`axi_lite_slave` + `reg_block` + `sync2_ff` + `reset_sync` + top** | **0.5 W/cycle、0.5 R/cycle、聚合 1.0** | **1 cycle** | **183 / 320** | **低-中** | **选中：验证/形式边界清晰，CDC 可审查性最高，同步单元可复用，面积代价小** |
| C | 细粒度拆出 decoder / reg_file / irq_block / response_unit | 0.5 W/cycle、0.5 R/cycle、聚合 1.0 | 1 cycle | 193 / 360 | 中 | 对 8 寄存器过度拆分；解码→寄存器→响应跨模块组合路径，错误优先级和 read-before-write 需要三方对齐；集成 formal 成本高 |

吞吐/延迟三案相同，因为 G1 已冻结固定 1-cycle 响应和每通道 2-cycle 服务率。
差异在验证/形式成本、CDC 可审查性、复用和面积。

---

## 3. 量化依据

### 3.1 工作负载

- W1：1W + 1R 并发、背靠背、`bready=rready=1`；地址混合映射/错误。
- W2/W3：只写/只读背靠背。
- W4：B/R 随机反压，概率 `p`；每通道吞吐 `p/(1+p)`。
- W5：同地址读写同沿，检查 read-before-write。
- W6：AW 先到 / W 先到 / 同沿；固定 AW-W skew 的主机受限吞吐 `1/(skew+2)`。

所有方案使用同一工作负载和假设；详见 `architecture.md` 第 3 节。

### 3.2 模型结果

`perf_model.py` 自检（`python3 -m unittest discover -s
flow/tasks/AXI_LITE_REGFILE/S2_arch -p 'perf_model.py' -v`）7 个测试通过：

- 1000 笔背靠背写：吞吐 0.500 writes/cycle，延迟 1 cycle，AW/W pending
  最大深度 1。
- 1000 笔背靠背读：吞吐 0.500 reads/cycle，延迟 1 cycle。
- 1W+1R 并发：聚合 1.000 txn/cycle。
- 反压 `p=0.2/0.5/0.8`：模拟吞吐与 `p/(1+p)` 手算一致（±0.02）。
- AW-W skew 0/1/4：`1/(skew+2)` = 0.500/0.333/0.167。
- 面积顺序：A < B < C；B 相对 A 的 LUT4 开销 <15%，C >15%。
- 评分条件：基线 B 胜；面积单独 A 胜；复用单独 C 胜。

日志：`evidence/perf_model_selftest.log`。

### 3.3 面积/FF 估算

B 的 181 FF 基线：

| 类别 | FF |
|---|---:|
| 寄存器状态（`SCRATCH`、`SCRATCH2`、`CTRL.ENABLE`、`IRQ_STATUS`、`IRQ_ENABLE`） | 73 |
| AW/W 捕获 | 50 |
| B/R 响应 | 38 |
| IRQ 状态（`ff2_q`、`armed`、`arm_count`） | 10 |
| IRQ 2FF | 8 |
| `reset_sync` | 2 |
| **合计** | **181** |

B 取 183（+2 接口余量）；LUT4 约 320（A 约 300，C 约 360）。估算为综合前、
4-input LUT 等价、±20%；综合可能展平模块边界，实际差异可能更小。

### 3.4 加权评分

权重：验证/形式 30%、CDC 20%、面积 15%、复用 15%、集成风险 20%。

| 方案 | 验证 | CDC | 面积 | 复用 | 风险 | 加权分 |
|---|---:|---:|---:|---:|---:|---:|
| A | 2 | 2 | 5 | 1 | 3 | 2.50 |
| **B** | **5** | **5** | **3** | **4** | **4** | **4.35** |
| C | 3 | 4 | 2 | 5 | 2 | 3.15 |

敏感性：面积单独 → A；复用单独 → C；验证/CDC 单独 → B。当前任务没有硬面积
目标，且 DoD 明确要求 formal/CDC 证据，因此 B 的加权优势直接对应验收需求。

---

## 4. 后果

### 4.1 正面

- AXI 协议和寄存器/IRQ 语义可以分别做 block-level formal；反例定位更快。
- 两条 CDC 路径是两个命名实例，结构检查可以写成明确规则；满足 task brief 的
  CDC 证据要求。
- `sync2_ff`、`reset_sync`、`axi_lite_slave` 可复用；后续任务不必重写同步单元。
- 内部接口把“同周期请求/读数据”契约显式化；S3/S5 不容易把 1-cycle 响应实现成
  2-cycle。
- 面积代价小（相对 A 约 +1.1% FF、+6.7% LUT4，综合前估算）。

### 4.2 负面/代价

- 多出内部 `wr_*`/`rd_*` 接口和 top 集成验证。
- 内部同周期请求契约是主要实现风险；必须用 formal + 定向测试锁定。
- 读 mux 关键路径跨 `axi_lite_slave`/`reg_block` 边界（`rd_addr` → `reg_block`
  → `rd_data` → `rdata_q`）；S3 必须在 timing.md 中记录。
- 比 A 多 2 个 FF、约 20 LUT4（估算）；若面积变成硬约束，A 可能重新胜出。

---

## 5. 风险与缓解

| 风险 | 影响 | 缓解 | Owner |
|---|---|---|---|
| `wr_valid` 被实现成寄存脉冲 | 写延迟 2 cycles，违反 `F-017` | `architecture.md` 8.6 契约；top formal 固定延迟；定向同沿/先到测试 | microarchitect / rtl-designer |
| `rd_data` 依赖写请求 | 同沿读写变成 write-through，违反 `F-018` | 读 mux 只依赖 `rd_addr` 和当前状态；formal 检查 `rd_data` 与 `wr_*` 无关 | rtl-designer / verif |
| 复位/READY gating 错误 | 复位期间握手或响应 | `reset_sync` 契约 + formal + 事务中复位测试 | rtl-designer / verif |
| `irq_src_i` 旁路/增加第三级 | CDC/IRQ 语义错误 | 结构检查 7 条 + top formal + code review | rtl-designer / signoff |
| 误用 `sync2_ff` 做复位同步 | 释放时序错误 | 独立 `reset_sync`；契约评审 | rtl-designer |
| IRQ arming 边界漏测 | 漏中断/多中断 | block formal + `model.py` 对比 + 定向 IRQ 测试 | verif |
| 形式假设过强 | 掩盖 bug | S4 假设评审；CDC 按异步输入处理 | verif-planner |
| 面积估算偏差 >20% | 选型依据减弱 | S5 综合报告；超 20% 评估回 A/C | rtl-designer / signoff |

---

## 6. 重评估条件

以下任一条件出现时，必须回到 S2 重新选型：

1. 出现硬频率目标，且读地址→解码→8:1 mux→`rdata_q` 路径不能在 1 cycle 内收敛。
   任何读流水化都会把读延迟变成 2 cycles，违反 `F-017`；必须先回 G1。
2. 需求增加多 outstanding、突发、ID、QoS，或需要接受同通道第二个请求；需要
   FIFO/skid buffer，当前 1-deep 捕获结构不再够。
3. 寄存器数量增长到 16–32 个以上，或同一 decoder/IRQ 要被多个块复用；方案 C
   可能胜出。
4. 面积变成硬上限（例如 <300 LUT4 或 <180 FF）；方案 A 可能胜出。
5. 工具链无法支持多模块/参数化/`ASYNC_REG`，或形式工具无法做分层证明；需要
   重新评估分区。
6. `irq_src_i` 从 4-bit 逐 bit level 变成需要位间一致性的总线，或增加新的异步
   输入；CDC 结构和验证成本需要重算。
7. G1 契约变化（端口、寄存器映射、响应策略、W1C/IRQ 语义）；S2 结论自动失效，
   按新 G1 重新评估。

---

## 7. 证据索引

| 证据 | 路径 | 证明什么 |
|---|---|---|
| 架构探索 | `architecture.md` | 三方案结构、量化比较、选定架构、接口/CDC/性能/验证/风险 |
| 性能/资源模型 | `perf_model.py` | 吞吐/延迟/反压/skew/面积/评分可执行模型 |
| 模型自检日志 | `evidence/perf_model_selftest.log` | 7 个测试通过（吞吐、延迟、反压、skew、面积顺序、评分条件） |
| 设计拷问 | `grill.md` | 14 个 S2 问题全部 resolved，覆盖选项、边界、同步、复位、响应、W1C/IRQ、formal/TB、面积/风险 |
| G1 契约 | `../S1_spec/spec.md`、`../S1_spec/regmap.yaml` | 接口/寄存器/语义来源 |
| G1 决策 | `../S1_spec/open_questions.md` | D-01…D-26 |
| S0 约束 | `../S0_intake/task_brief.md` | 范围、语言、CDC/DoD |
