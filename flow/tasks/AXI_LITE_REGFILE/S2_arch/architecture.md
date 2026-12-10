# 架构探索：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S2_arch` |
| Owner | `arch-explorer` |
| Status | Ready for review |
| Version | 1 |
| Gate | 无（S2 无 gate；结论供 S3/G2 使用） |
| Inputs | `../S1_spec/spec.md`、`../S1_spec/regmap.yaml`、`../S1_spec/model.py`、`../S1_spec/open_questions.md`、`../S0_intake/task_brief.md` |
| Companion artifacts | `decision.md`、`grill.md`、`perf_model.py`、`evidence/perf_model_selftest.log` |

本文档在 G1 冻结的接口、寄存器映射、错误策略和中断语义内比较架构方案，选定
一个方案，并冻结 S3 必须遵守的模块划分、内部接口、时钟/复位/CDC 结构、性能预算
和验证策略。S2 不写 RTL，也不改变任何 `F-xxx` 需求。

---

## 1. 目的与范围

S2 要回答三个问题：

1. 这个模块真正的结构驱动力是什么？哪些需求只是功能细节，不改变模块边界？
2. 至少三个可信方案在吞吐、延迟、面积、组合深度、验证/形式成本、CDC
   可审查性、复用和风险上如何比较？
3. 选定方案后，S3 可以依赖哪些模块接口和时序契约？

范围边界：

- 只使用 `aclk` 一个时钟域；只允许 `irq_src_i` 2FF 和复位释放 2FF 两条 CDC。
- 8 个 32-bit 寄存器，1 写 + 1 读可并发，同通道 1 outstanding。
- 固定 1-cycle 响应，无等待状态；B/R 无顺序保证。
- 不实现 AXI4 突发、ID、QoS、Region、多 outstanding、低功耗、DFT、STA。
- 不改变 G1 的端口列表、寄存器映射、响应编码、错误优先级、W1C/IRQ 语义。

---

## 2. 驱动架构的需求

只有会改变结构的约束才列入下表。功能细节（例如某个保留位读 0）由模块内部实现，
不驱动模块划分。

| 驱动力 | 需求/约束 | 结构后果 |
|---|---|---|
| 单时钟 + 受控 CDC | `F-002`、`F-009`、`F-050`、`F-051`、`F-052`：只有 `aclk`；只允许 `irq_src_i` 2FF 和复位释放 2FF | 两条 CDC 路径必须可以被结构检查单独定位；同步器做成独立模块/实例，不埋进 AXI 或寄存器逻辑 |
| 固定 1-cycle 响应 | `F-017`、`F-052`：写副作用在 AW/W 较晚握手沿；`bvalid` 下一周期；读数据在 AR 沿采样，`rvalid` 下一周期；无等待状态 | 内部写请求必须在较晚握手沿同周期有效；读数据必须是 AR 地址的组合输出并在 AR 沿采样；不能插入请求 FIFO 或额外流水级 |
| 1W + 1R outstanding | `F-015`、`F-016`：同通道 1 outstanding；读写通道独立；AW/W 可任意顺序 | AW 和 W 各需 1 个独立捕获寄存器；写、读响应各 1 个保持寄存器；不需要仲裁器或事务 FIFO |
| 8 个寄存器 + W1C + IRQ | `F-020`…`F-045`：地址解码、RO/RW/W1C、字节选通、粘滞中断、使能掩码、组合 `irq_o` | 解码、寄存器、W1C、IRQ 边沿/arming 放在同一个功能块，保证同沿 set-wins 和 read-before-write 在一个 always_ff/always_comb 语义内 |
| 错误优先级 | `F-021`、`F-022`、`F-027`：非对齐/未映射 `DECERR` 优先于 RO 写 `SLVERR` | 读、写响应必须由同一个地址解码器产生，不能把解码拆到多个模块各自判断 |
| read-before-write | `F-018`：同沿读写同地址，读返回沿前值 | 读数据路径只依赖当前寄存器状态，不依赖 `wr_valid`/`wr_data`/`wr_strb`；写副作用只更新状态，不组合透传到读数据 |
| 验证/形式证据 | `task_brief.md` DoD：2FF、复位释放、AXI 稳定性、响应正确性、IRQ 属性都要有仿真和 formal 证据 | 协议与功能分离，允许 block-level formal；CDC 路径可被结构检查枚举 |
| 面积/频率目标 | `A13`：不设硬目标；S1 不声称 timing closure | 面积不是硬约束；选型以验证/CDC/复用为主，面积为次要判据 |

**结论：** 吞吐和延迟已经被 G1 冻结为固定 1-cycle 响应和每通道 2-cycle 服务率，
架构方案不会改变这些数字。真正区分方案的是**验证/形式成本、CDC 可审查性、复用
价值和集成风险**，面积是次要因素。

---

## 3. 工作负载与比较口径

所有方案使用同一组工作负载和同一组假设。方案差异只来自模块划分，不来自协议
时序，因此吞吐/延迟数字对 A/B/C 相同；比较重点放在面积、组合深度、形式属性
数量、CDC 审查和集成风险上。

### 3.1 工作负载

| ID | 工作负载 | 目的 |
|---|---|---|
| W1 | 1W + 1R 并发，背靠背，`bready=rready=1`，地址混合映射/错误 | 峰值聚合吞吐；验证读写独立性 |
| W2 | 只写，背靠背，`bready=1` | 写通道服务率 |
| W3 | 只读，背靠背，`rready=1` | 读通道服务率 |
| W4 | B/R 随机反压，`ready` 概率 `p` | 反压吞吐/延迟；确认无死锁 |
| W5 | 同地址读写同沿完成 | read-before-write 功能检查 |
| W6 | AW 先到 / W 先到 / 同沿到达；固定 AW-W skew | 写通道配对和延迟敏感性 |

### 3.2 假设

- 主机遵守 AXI4-Lite（A1）：VALID/载荷在 READY 前稳定；复位期间不驱动 VALID。
- 同通道 1 outstanding（A7）；主机不会在 B/R 完成前发起同通道第二个事务。
- 无突发、无 ID、无 QoS/Region；每次事务 1 个数据 beat。
- `reg_block` 每周期都能接受请求（`wr_ready=rd_ready=1`），因此不需要 skid buffer。
- 峰值吞吐假设 AW 和 W 对同一事务都尽早可用；AW-W skew 会降低**主机受限**吞吐，
  但不改变从设备 0.5 writes/cycle 的服务率。`perf_model.py` 给出
  `1/(skew+2)` 的主机受限吞吐公式。
- 面积估算为综合前、4-input LUT 等价、±20% 不确定度；综合可能跨模块边界展平，
  实际差异可能更小。

### 3.3 量化工具

`perf_model.py` 是本阶段的 spreadsheet-grade 模型，包含：

- 写/读通道 cycle-level 模拟（AW/W 独立、B/R 反压、1-deep 捕获）；
- 反压吞吐与手算公式 `p/(1+p)` 的对照；
- AW-W skew 的主机受限吞吐 `1/(skew+2)`；
- A/B/C 的 FF/LUT/组合级/形式属性估算；
- 基线加权评分与“面积单独”“复用单独”敏感性。

自检：`python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/S2_arch -p 'perf_model.py' -v`
共 7 个测试通过；日志见 `evidence/perf_model_selftest.log`。

---

## 4. 设计空间

### 4.1 方案 A：单模块 `axi_lite_regfile`

```text
axi_lite_regfile
├─ reset synchronizer (inline 2FF)
├─ IRQ 2FF + edge detect + arming (inline)
├─ AXI AW/W/B + AR/R channel FSM (inline)
├─ address decode + response generation (inline)
├─ register file + W1C + IRQ status/enable (inline)
└─ irq_o combinational (inline)
```

**结构：** 一个 SystemVerilog 模块完成所有功能。复位同步器、IRQ 同步器、AXI
通道、解码、寄存器、W1C 和 IRQ 都在同一层次。

**优点：**

- 文件/模块数量最少，顶层集成最简单。
- 面积估算最小：没有跨模块端口、没有内部 valid/ready 接口开销。
- 对一个一次性、无复用需求的小模块，代码量最少。

**缺点：**

- AXI 协议状态和寄存器/IRQ 状态耦合在一个状态空间里；block-level formal 没有
  自然边界，所有属性必须在完整设计上证明。
- 两条 CDC 路径埋在模块内部；结构检查必须扫描整个模块，容易漏掉“在 ff1 上做
  边沿检测”或“IRQ 同步器被旁路”这类错误。
- `sync2_ff`、`reset_sync`、`axi_lite_slave` 不能复用；寄存器映射变化会触碰 AXI
  逻辑，回归范围大。
- 调试时波形层次浅，但信号多；定位“协议问题还是寄存器语义问题”更慢。

**适用条件：** 面积是硬约束（例如 <300 LUT4 或 <180 FF）、模块一次性使用、
不需要 block-level formal、CDC 审查可以接受单模块扫描。

### 4.2 方案 B：协议/功能分离 + 可复用同步单元

```text
axi_lite_regfile (top, wiring only)
├─ u_reset_sync : reset_sync
│    aresetn ──► 2FF reset synchronizer ──► rst_n
├─ u_irq_sync   : sync2_ff #(.WIDTH(4))
│    irq_src_i ──► ff1 ──► ff2 ──► irq_sync[3:0]
├─ u_axi_slave  : axi_lite_slave
│    AXI channels, AW/W capture, B/R response, same-cycle reg request
└─ u_reg_block  : reg_block
     address decode, registers, read mux, W1C, IRQ edge/arming, irq_o
```

**结构：**

- `axi_lite_slave` 只负责 AXI4-Lite 五通道握手、AW/W 独立捕获、B/R 响应生成和
  reset/READY gating。它把 AXI 事务转换成同周期的 `wr_*` / `rd_*` 寄存器接口。
- `reg_block` 只负责地址解码、寄存器状态、读数据 mux、写副作用、W1C、IRQ 边沿
  检测/arming、`irq_o`。它看到的 IRQ 输入已经是 `sync2_ff` 的 `ff2` 输出。
- `sync2_ff #(WIDTH)` 是通用 2FF 数据同步器；`reset_sync` 是专用 2FF 复位同步器。
- top 只做端口和实例连线，不含功能逻辑。

**优点：**

- **验证/形式：** `axi_lite_slave` 可以在“抽象寄存器接口”上证明 AXI 协议；
  `reg_block` 可以在没有 AXI 状态空间的情况下证明解码/寄存器/W1C/IRQ；top 只需
  证明两者连接契约和端到端属性。形式状态空间更小，反例更容易定位。
- **CDC：** 两条 CDC 路径是两个命名实例，`sync2_ff` 和 `reset_sync` 有独立契约；
  结构检查只需确认 `irq_src_i` 只进 `u_irq_sync.d_i`、`aresetn` 只进
  `u_reset_sync.arst_ni`，以及两级之间没有组合逻辑。
- **复用：** `sync2_ff` 可用于任何单 bit/总线 level 同步；`reset_sync` 可用于任何
  单时钟块；`axi_lite_slave` 可配不同 `reg_block`；`reg_block` 可配 APB/AXI-Lite
  包装。对本任务，复用价值主要体现在验证复用和后续任务。
- **调试：** 协议失败看 `axi_lite_slave`，寄存器/IRQ 失败看 `reg_block`，波形层次
  与 spec 的 F 编号对应更直接。

**缺点：**

- 多出内部 `wr_*`/`rd_*` 接口和模块边界；综合前面积略大。
- 内部接口有一个关键时序契约：`wr_valid` 必须在较晚 AW/W 握手沿同周期有效，
  `rd_data` 必须在 AR 沿同周期组合有效。S3 实现错一步就会变成 2-cycle 响应。
- 需要一条 top-level 集成 formal/仿真来证明连接正确。

**适用条件：** 验证/形式证据和 CDC 审查是明确目标，面积没有硬上限，模块有复用
可能。本任务满足这些条件。

### 4.3 方案 C：细粒度拆分

```text
axi_lite_regfile (top)
├─ reset_sync
├─ sync2_ff #(4)
├─ axi_lite_slave
├─ addr_decoder
├─ reg_file
├─ irq_block
└─ response_unit
```

**结构：** 在 B 的基础上进一步拆出独立地址解码器、寄存器文件、IRQ 块和响应单元。
每个块只做一件事，理论上可以独立复用和独立 formal。

**优点：**

- 最大隔离度；地址解码器、IRQ 块可以跨多个寄存器文件复用。
- 每个小块的 formal 属性最少，单块证明深度最低。
- 对很大的寄存器文件或多实例 SoC，模块复用价值高。

**缺点：**

- 对 8 个寄存器来说过度拆分：解码 → 寄存器 → 响应跨三个模块，组合路径跨边界，
  关键路径可能比 B 多 1 级；面积和布线开销更大。
- 错误优先级（`F-027`）必须在 decoder/response 之间保持一致；拆开后容易出现
  “decoder 判 DECERR、response 又判 SLVERR”的不一致，需要额外集成属性。
- W1C/IRQ 的 set-wins 和 read-before-write 需要 `reg_file`、`irq_block`、
  `response_unit` 三方对齐；接口数量多，集成 formal 成本高。
- 代码/评审/维护开销最大；对本任务是一次性 8 寄存器块，复用收益是推测性的。

**适用条件：** 同一 decoder/IRQ 块要被多个寄存器文件实例复用，或寄存器数量增长到
16–32 个以上，或组织要求每个小功能独立签核。本任务不满足。

---

## 5. 量化比较

### 5.1 吞吐与延迟

所有方案都保持 G1 的固定 1-cycle 响应和每通道 2-cycle 服务率，因此下表数字相同。
这不是“没有比较”，而是说明**性能不是选型驱动力**；选型由验证/CDC/复用/风险决定。

| 方案 | 写吞吐 | 读吞吐 | 聚合吞吐（1W+1R） | 写延迟 | 读延迟 | 等待状态 |
|---|---:|---:|---:|---:|---:|---:|
| A | 0.5 writes/cycle | 0.5 reads/cycle | 1.0 txn/cycle | 1 cycle | 1 cycle | 0 |
| B | 0.5 writes/cycle | 0.5 reads/cycle | 1.0 txn/cycle | 1 cycle | 1 cycle | 0 |
| C | 0.5 writes/cycle | 0.5 reads/cycle | 1.0 txn/cycle | 1 cycle | 1 cycle | 0 |

反压下的每通道吞吐为 `p/(1+p)`（`p` 为 BREADY/RREADY 为 1 的概率），模型与手算
一致；没有死锁。AW-W skew 下主机受限写吞吐为 `1/(skew+2)`；这是主机行为，不是
从设备服务率。

### 5.2 资源与验证成本估算

| 方案 | 结构 | FF（估算） | LUT4（估算） | 读路径组合级 | 形式属性（估算） | 验证工作量指数 | CDC 可审查性 | 复用 | 集成风险 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| A | 单模块 | 181 | 300 | 4 | 34 | 1.15 | 2/5 | 1/5 | 中 |
| B | 协议/功能分离 + 同步单元 | 183 | 320 | 4 | 39 | 1.00 | 5/5 | 4/5 | 低-中 |
| C | 细粒度拆分 | 193 | 360 | 5 | 52 | 1.35 | 4/5 | 5/5 | 中 |

属性数量是估算；验证工作量指数综合了状态空间大小、接口数量、反例定位和调试
成本，不是属性数的线性函数。B 的总属性数略高于 A，但被拆成两个小状态空间加一个
集成证明，证明深度和定位成本更低。

**FF 估算口径（B，181 基线）：**

| 类别 | FF | 说明 |
|---|---:|---|
| 寄存器状态 | 73 | `SCRATCH` 32 + `SCRATCH2` 32 + `CTRL.ENABLE` 1 + `IRQ_STATUS` 4 + `IRQ_ENABLE` 4；`ID`/`VERSION` 是常量，`STATUS` 是组合读 |
| AW/W 捕获 | 50 | `awaddr_q` 12 + `wdata_q` 32 + `wstrb_q` 4 + `aw_pending` 1 + `w_pending` 1 |
| B/R 响应 | 38 | `rdata_q` 32 + `rresp_q` 2 + `rvalid_q` 1 + `bresp_q` 2 + `bvalid_q` 1 |
| IRQ 状态 | 10 | `ff2_q` 4 + `armed` 4 + `arm_count` 2 |
| IRQ 2FF | 8 | 2 级 × 4 bit |
| reset_sync | 2 | 2FF reset synchronizer |
| **合计** | **181** | B 允许 +2 的接口/布线余量，取 183 |

**LUT4 估算口径：** 读 mux ~96（32 bit × 8:1，约 3 LUT4/bit）、写字节合并/W1C/IRQ
~60、地址解码 ~32、AXI 握手/捕获/响应 ~100、杂项/布线余量 ~12；合计约 300（A，
各项为估算，不严格相加）。B 的内部接口和模块边界增加约 7%，C 的
decoder/response 拆分增加约 20%。这些是综合前估算，±20% 不确定度；综合可能
展平模块边界，实际差异可能更小。

### 5.3 加权评分

权重：验证/形式 30%、CDC 20%、面积 15%、复用 15%、集成风险 20%。分数 1–5，越高
越好；硬需求（吞吐/延迟/功能）已全部满足，不参与平均。

| 方案 | 验证 | CDC | 面积 | 复用 | 风险 | 加权分 |
|---|---:|---:|---:|---:|---:|---:|
| A | 2 | 2 | 5 | 1 | 3 | 2.50 |
| B | 5 | 5 | 3 | 4 | 4 | **4.35** |
| C | 3 | 4 | 2 | 5 | 2 | 3.15 |

敏感性：

- **面积单独：** A 胜出（5 vs 3 vs 2）。如果面积变成硬约束，回到 A。
- **复用单独：** C 胜出（5 vs 4 vs 1）。如果 decoder/IRQ 要被多个块复用，回到 C。
- **验证/CDC 单独：** B 胜出。B 的 block-level formal 和命名 CDC 实例是本任务
  DoD 的直接证据路径。

---

## 6. 方案选择

**选中方案：B（`axi_lite_slave` + `reg_block` + `sync2_ff` + `reset_sync` + top）。**

理由按优先级：

1. **验证/形式证据最直接。** 本任务的 DoD 要求 2FF、复位释放、AXI 稳定性/响应
   正确性、IRQ 属性有仿真和 formal 证据。B 允许把 AXI 协议证明和寄存器/IRQ
   语义证明分开；A 把所有属性压在一个状态空间里，C 把集成属性数量放大。B 的
   验证工作量指数 1.00，低于 A 的 1.15 和 C 的 1.35。
2. **CDC 可审查性最高。** 两条 CDC 路径是两个命名实例；`sync2_ff` 和
   `reset_sync` 有独立契约；结构检查可以写成“`irq_src_i` 只连到
   `u_irq_sync.d_i`，`aresetn` 只连到 `u_reset_sync.arst_ni`”这样的可执行规则。
   A 需要扫描整个模块；C 没有额外 CDC 收益。
3. **复用价值/成本比最好。** `sync2_ff`、`reset_sync`、`axi_lite_slave` 都可以
   直接复用；`reg_block` 可以换总线包装。C 的 decoder/IRQ 复用对本任务是一次性
   8 寄存器块，收益是推测性的。
4. **面积代价可接受。** B 相对 A 约 +1.1% FF、+6.7% LUT4（综合前估算）；任务没有
   硬面积目标（A13）。A 只有在面积成为硬约束时才重新胜出。
5. **风险可控。** B 的主要风险是内部同周期请求/读数据契约；这个契约明确、可写
   formal、可用定向测试覆盖。C 的多模块集成风险更高。

**被否方案：**

- **A 被否：** 面积最小，但协议/功能/CDC 耦合，block-level formal 和 CDC 结构
  检查更困难，复用为零。它会在“面积硬上限 + 一次性使用 + 接受单模块 formal”
  的条件下重新胜出。
- **C 被否：** 隔离度最大，但对 8 寄存器过度拆分，跨模块组合路径和集成 formal
  成本高。它会在“decoder/IRQ 被多实例复用”或“寄存器数量显著增长”的条件下重新
  胜出。

**重新评估触发条件：**

- 出现硬频率目标，且读地址→解码→8:1 mux→`rdata` 路径不能在 1 cycle 内收敛。
  任何读流水化都会把读延迟变成 2 cycles，违反 `F-017`，必须先回 G1。
- 出现多 outstanding、突发、ID、QoS，或需要接受第二个同通道请求；需要 FIFO/skid
  buffer，架构回到 S2。
- 寄存器数量增长到 16–32 个以上，或同一 decoder/IRQ 要被多个块复用；C 可能胜出。
- 面积变成硬上限（例如 <300 LUT4 或 <180 FF）；A 可能胜出。
- 工具链无法支持多模块/参数化/`ASYNC_REG` 属性，或形式工具无法处理分层证明；
  需要重新评估分区。
- `irq_src_i` 从 4 bit 增长到多 bit 总线且需要保持一致性；当前逐 bit 2FF 仍可用，
  但要重新评估 arming/边沿检测结构和验证成本。

---

## 7. 选定架构与模块划分

### 7.1 顶层结构

```text
                         ┌──────────────────────────────────────────────┐
                         │              axi_lite_regfile                │
                         │                                              │
  aresetn ───────────────┼──► u_reset_sync ──► rst_n ──┬──┬──┬──┬──┐   │
                         │      (2FF reset sync)        │  │  │  │  │   │
  irq_src_i[3:0] ────────┼──► u_irq_sync ──► irq_sync  │  │  │  │  │   │
                         │      (sync2_ff #4)           │  │  │  │  │   │
                         │                              │  │  │  │  │   │
  AXI4-Lite ─────────────┼──► u_axi_slave ◄─────────────┘  │  │  │  │   │
                         │      │  wr_* / rd_*              │  │  │  │   │
                         │      ▼                          │  │  │  │   │
                         │   u_reg_block ◄─────────────────┘  │  │  │   │
                         │      │  irq_o                       │  │  │   │
                         │      └──────────────────────────────┘  │  │   │
                         │                                        │  │   │
  irq_o ◄────────────────┼────────────────────────────────────────┘  │   │
                         └──────────────────────────────────────────────┘
```

top 只做端口和实例连线，不含功能逻辑。所有功能状态在 `axi_lite_slave` 或
`reg_block` 内；所有时钟/复位同步在 `u_reset_sync` / `u_irq_sync` 内。

### 7.2 模块职责

| 模块 | 职责 | 关键状态 | 主要需求 |
|---|---|---|---|
| `axi_lite_regfile`（top） | 端口、实例连线、`rst_n`/`irq_sync`/`wr_*`/`rd_*` 布线 | 无 | `F-001`、`F-002`、`F-009`、`F-050` 的结构部分 |
| `reset_sync` | `aresetn` 异步置位、2FF 同步释放内部 `rst_n` | 2 个 FF | `F-003`、`F-005`、`F-052` |
| `sync2_ff #(WIDTH)` | 通用 2FF 数据同步器；本任务 `WIDTH=4` 同步 `irq_src_i` | 2×WIDTH FF | `F-045`、`F-051`、`F-009`/`F-050` 的结构部分 |
| `axi_lite_slave` | AXI4-Lite 五通道握手、AW/W 独立捕获、B/R 响应、reset/READY gating、同周期 `wr_*`/`rd_*` 请求 | AW/W 捕获、B/R 响应、pending 状态 | `F-005`、`F-006`、`F-007`、`F-008`、`F-010`…`F-019`、`F-026`、`F-046`、`F-052`（READY 部分） |
| `reg_block` | 地址解码、寄存器状态、读数据 mux、写副作用、W1C、IRQ 边沿/arming、`irq_o` | 寄存器、`ff2_q`、`armed`、`arm_count` | `F-004`、`F-020`…`F-045`、`F-047`…`F-049`、`F-051`（边沿/arming 部分）、`F-053`、`F-054` |

建议文件布局（S5 可微调文件名，但模块边界不变）：

```text
rtl/core/axi_lite_regfile.sv   // top
rtl/core/axi_lite_slave.sv
rtl/core/reg_block.sv
rtl/core/sync2_ff.sv
rtl/core/reset_sync.sv
```

---

## 8. 接口定义

### 8.1 顶层端口（与 G1 完全一致）

顶层端口列表冻结，不增加、不删除、不改位宽。`awprot`/`arprot` 在 top 接收，
但被有意忽略（`F-008`）；不得因 PROT 产生错误。

| 信号 | 方向 | 位宽 | 时钟/复位域 | 复位值 | 说明 |
|---|---|---:|---|---|---|
| `aclk` | input | 1 | Clock | N/A | 唯一时钟。 |
| `aresetn` | input | 1 | 异步置位；内部 2FF 同步释放 | N/A | 低有效复位。 |
| `awaddr` | input | 12 | `aclk` | N/A | 写地址，字节地址。 |
| `awprot` | input | 3 | `aclk` | N/A | 写保护属性，忽略。 |
| `awvalid` | input | 1 | `aclk` | N/A | 写地址有效。 |
| `awready` | output | 1 | `aclk` | `0`（内部复位期间；释放后空闲为 `1`） | 写地址就绪。 |
| `wdata` | input | 32 | `aclk` | N/A | 写数据。 |
| `wstrb` | input | 4 | `aclk` | N/A | 写字节选通。 |
| `wvalid` | input | 1 | `aclk` | N/A | 写数据有效。 |
| `wready` | output | 1 | `aclk` | `0`（内部复位期间；释放后空闲为 `1`） | 写数据就绪。 |
| `bresp` | output | 2 | `aclk` | `2'b00` | 写响应；仅 `bvalid=1` 时有效。 |
| `bvalid` | output | 1 | `aclk` | `0` | 写响应有效。 |
| `bready` | input | 1 | `aclk` | N/A | 写响应就绪。 |
| `araddr` | input | 12 | `aclk` | N/A | 读地址，字节地址。 |
| `arprot` | input | 3 | `aclk` | N/A | 读保护属性，忽略。 |
| `arvalid` | input | 1 | `aclk` | N/A | 读地址有效。 |
| `arready` | output | 1 | `aclk` | `0`（内部复位期间；释放后空闲为 `1`） | 读地址就绪。 |
| `rdata` | output | 32 | `aclk` | `0x0000_0000` | 读数据；仅 `rvalid=1` 时有效。 |
| `rresp` | output | 2 | `aclk` | `2'b00` | 读响应；仅 `rvalid=1` 时有效。 |
| `rvalid` | output | 1 | `aclk` | `0` | 读响应有效。 |
| `rready` | input | 1 | `aclk` | N/A | 读响应就绪。 |
| `irq_src_i` | input | 4 | 异步数据输入；2FF 到 `aclk` | N/A | 4 位 level-sensitive 中断源，高有效。 |
| `irq_o` | output | 1 | 组合，源自 `aclk` 状态 | `0` | `irq_o = \|(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])`。 |

### 8.2 `axi_lite_slave` 端口

| 信号 | 方向 | 位宽 | 说明 |
|---|---|---:|---|
| `aclk` | input | 1 | 时钟。 |
| `rst_ni` | input | 1 | 内部复位，低有效；异步置位、同步释放。 |
| `awaddr` / `awprot` / `awvalid` | input | 12 / 3 / 1 | AXI 写地址通道；`awprot` 忽略。 |
| `awready` | output | 1 | `rst_ni & ~aw_pending_q & ~bvalid_q`。 |
| `wdata` / `wstrb` / `wvalid` | input | 32 / 4 / 1 | AXI 写数据通道。 |
| `wready` | output | 1 | `rst_ni & ~w_pending_q & ~bvalid_q`。 |
| `bresp` / `bvalid` / `bready` | output / output / input | 2 / 1 / 1 | AXI 写响应通道。 |
| `araddr` / `arprot` / `arvalid` | input | 12 / 3 / 1 | AXI 读地址通道；`arprot` 忽略。 |
| `arready` | output | 1 | `rst_ni & ~rvalid_q`。 |
| `rdata` / `rresp` / `rvalid` / `rready` | output / output / output / input | 32 / 2 / 1 / 1 | AXI 读响应通道。 |
| `wr_valid` | output | 1 | 同周期写请求有效，恰在 AW/W 较晚握手沿为 1。 |
| `wr_addr` | output | 12 | 本次写地址；AW 本拍握手用 `awaddr`，否则用 `awaddr_q`。 |
| `wr_data` | output | 32 | 本次写数据；W 本拍握手用 `wdata`，否则用 `wdata_q`。 |
| `wr_strb` | output | 4 | 本次写字节选通；同上。 |
| `wr_ready` | input | 1 | 1 表示 `reg_block` 接受；本架构恒为 `rst_ni`。 |
| `wr_resp` | input | 2 | 本次写的组合响应；`OKAY`/`SLVERR`/`DECERR`。 |
| `rd_valid` | output | 1 | 同周期读请求有效，恰在 AR 握手沿为 1。 |
| `rd_addr` | output | 12 | 本次读地址，等于 `araddr`。 |
| `rd_ready` | input | 1 | 1 表示 `reg_block` 接受；本架构恒为 `rst_ni`。 |
| `rd_data` | input | 32 | 本次读的组合数据；由 `reg_block` 从 `rd_addr` 和当前状态产生。 |
| `rd_resp` | input | 2 | 本次读的组合响应；映射读 `OKAY`，错误读 `DECERR`。 |

### 8.3 `reg_block` 端口

| 信号 | 方向 | 位宽 | 说明 |
|---|---|---:|---|
| `aclk` | input | 1 | 时钟。 |
| `rst_ni` | input | 1 | 内部复位。 |
| `wr_valid` | input | 1 | 同周期写请求有效。 |
| `wr_addr` | input | 12 | 写地址。 |
| `wr_data` | input | 32 | 写数据。 |
| `wr_strb` | input | 4 | 写字节选通。 |
| `wr_ready` | output | 1 | 恒为 `rst_ni`；无等待状态。 |
| `wr_resp` | output | 2 | 组合写响应，按地址/访问类型编码。 |
| `rd_valid` | input | 1 | 同周期读请求有效。 |
| `rd_addr` | input | 12 | 读地址。 |
| `rd_ready` | output | 1 | 恒为 `rst_ni`；无等待状态。 |
| `rd_data` | output | 32 | 组合读数据；只依赖 `rd_addr` 和当前寄存器状态。 |
| `rd_resp` | output | 2 | 组合读响应。 |
| `irq_sync_i` | input | 4 | `sync2_ff` 的 `ff2` 输出，已同步到 `aclk`。 |
| `irq_o` | output | 1 | 组合中断输出。 |

### 8.4 `sync2_ff` 契约

```systemverilog
module sync2_ff #(
  parameter int WIDTH = 1
) (
  input  logic             clk_i,
  input  logic             rst_ni,  // async assert, synchronous release from reset_sync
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
| 属性 | 两级触发器加 `(* ASYNC_REG = "TRUE" *)`（工具不支持时忽略，不影响功能）。 |
| 用途 | 本任务只实例化一次：`WIDTH=4`，`d_i=irq_src_i`，`q_o=irq_sync`。 |
| 不做 | 不做边沿检测、不做 arming、不做复位同步；这些在 `reg_block` / `reset_sync`。 |

### 8.5 `reset_sync` 契约

```systemverilog
module reset_sync (
  input  logic clk_i,
  input  logic arst_ni,  // aresetn, asynchronous assert
  output logic rst_ni    // internal reset, asynchronous assert, synchronous release
);
```

| 项目 | 契约 |
|---|---|
| 结构 | 两级触发器，D 端接 `1'b1`，两级都由 `arst_ni` 异步清 0；`rst_ni = q2`。 |
| 异步置位 | `arst_ni=0` 时 `rst_ni` 异步为 0；不要求 `clk_i` 翻转。 |
| 同步释放 | `arst_ni=1` 后，第一个 `clk_i` 沿 `q1=1`，第二个沿 `q2=1`；`rst_ni` 在第二个沿后为 1。 |
| 组合逻辑 | 两级之间不得插入组合逻辑；`rst_ni` 只由 `q2` 驱动。 |
| 用途 | top 唯一复位源；`rst_ni` 扇出到 `axi_lite_slave`、`reg_block`、`sync2_ff`。 |
| 不做 | 不用 `rst_ni` 复位自己（无组合环）；不产生其他复位。 |

### 8.6 内部同周期请求契约（关键）

这是 B 方案最重要的集成契约。**内部请求不是寄存后的脉冲，而是与 AXI 较晚握手
同周期的组合请求。**

写请求：

- 当 AW 和 W 中较晚的一个在 `aclk` 沿握手时，`wr_valid` 在该沿**所在周期**为 1。
- `wr_addr` 选择：本拍 AW 握手则用 `awaddr`，否则用 `awaddr_q`。
- `wr_data` / `wr_strb` 选择：本拍 W 握手则用 `wdata` / `wstrb`，否则用
  `wdata_q` / `wstrb_q`。
- `reg_block` 在该沿更新寄存器；`wr_resp` 在同周期组合有效；`axi_lite_slave`
  在该沿把 `wr_resp` 采进 `bresp_q`，并在下一周期置 `bvalid_q=1`。
- `wr_ready` 必须为 1；本架构 `reg_block` 恒驱动 `rst_ni`。如果未来出现
  `wr_ready=0`，当前接口没有 skid buffer，会丢请求；必须回到 S2 重新设计。

读请求：

- 当 AR 在 `aclk` 沿握手时，`rd_valid` 在该沿所在周期为 1，`rd_addr=araddr`。
- `reg_block` 从 `rd_addr` 和当前寄存器状态组合产生 `rd_data` / `rd_resp`。
- `axi_lite_slave` 在该沿把 `rd_data` / `rd_resp` 采进 `rdata_q` / `rresp_q`，
  并在下一周期置 `rvalid_q=1`。
- `rd_ready` 必须为 1；本架构恒为 `rst_ni`。
- `rd_data` **不得**依赖 `wr_valid`、`wr_data`、`wr_strb`；否则同沿读写会变成
  write-through，违反 read-before-write（`F-018`）。

状态更新契约（S3 必须按此实现或证明等价）：

```text
aw_hs = awvalid & awready
w_hs  = wvalid  & wready
rd_valid = arvalid & arready

wr_valid = (aw_pending_q & w_hs) | (w_pending_q & aw_hs) | (aw_hs & w_hs)

aw_pending_next = (aw_pending_q | aw_hs) & ~wr_valid
w_pending_next  = (w_pending_q  | w_hs)  & ~wr_valid

bvalid_next = wr_valid | (bvalid_q & ~bready)
rvalid_next = rd_valid | (rvalid_q & ~rready)

if (wr_valid) begin
  bresp_q  <= wr_resp
  bvalid_q <= 1'b1
end else if (bvalid_q & bready) begin
  bvalid_q <= 1'b0
end

if (rd_valid) begin
  rdata_q  <= rd_data
  rresp_q  <= rd_resp
  rvalid_q <= 1'b1
end else if (rvalid_q & rready) begin
  rvalid_q <= 1'b0
end
```

- `aw_pending_next` / `w_pending_next` 中的 `~wr_valid` 保证“AW 先到 + W 后到”和
  “W 先到 + AW 后到”都在较晚握手沿同时消费两个捕获，不会把已配对的请求留成
  第二个 pending。
- `bvalid_q` / `rvalid_q` 只在握手沿更新；组合路径不依赖 `bready` / `rready`。

### 8.7 复位与 READY gating

| 条件 | `awready` / `wready` / `arready` | `bvalid` / `rvalid` | 载荷 | `irq_o` |
|---|---|---|---|---|
| `aresetn=0` 或 `rst_ni=0` | 0 | 0 | `bresp=rresp=0`、`rdata=0` | 0 |
| `rst_ni=1`，通道空闲 | 1 | 0 | 无效 | 由状态决定 |
| `rst_ni=1`，写事务进行中 | 对应 pending 通道为 0；另一通道按空闲规则 | 仅在 AW+W 后置 1 | 稳定 | 由状态决定 |
| `rst_ni=1`，读事务进行中 | `arready=0` | `rvalid` 按 AR 后置 1 | 稳定 | 由状态决定 |

- `awready = rst_ni & ~aw_pending_q & ~bvalid_q`
- `wready = rst_ni & ~w_pending_q & ~bvalid_q`
- `arready = rst_ni & ~rvalid_q`
- 所有状态触发器以 `rst_ni` 异步复位；`rst_ni` 由 `reset_sync` 异步置位、同步释放。
- 内部复位期间 READY=0；释放后空闲通道 READY=1；无额外恢复周期。

### 8.8 IRQ 2FF 与 per-bit arming 放置

| 功能 | 放置 | 理由 |
|---|---|---|
| `irq_src_i` 2FF | top 的 `u_irq_sync : sync2_ff #(4)` | CDC 路径命名、可结构检查；`reg_block` 只看到同步后的 `ff2` |
| `ff2_q` 边沿检测 | `reg_block` | 边沿检测是功能语义，不是 CDC；与 `armed`/`IRQ_STATUS` 同一 always_ff |
| `arm_count` / `armed[3:0]` | `reg_block` | 复位后 per-bit arming 与 `IRQ_STATUS` 置位强耦合；放一起保证“current ff2”采样点 |
| `IRQ_STATUS` / `IRQ_ENABLE` | `reg_block` | 寄存器语义和 W1C 同块 |
| W1C 清除 / set-wins | `reg_block` | 同沿 `set` 与 `clear` 在同一个 next-state 表达式里仲裁 |
| `irq_o` | `reg_block` 组合输出 | `F-043` 要求组合输出；top 只连线 |

关键实现约束：

- `irq_set[i] = irq_sync_i[i] & ~ff2_q[i]`；`ff2_q` 是 `irq_sync_i` 的上一拍。
- `irq_status_next[i] = (irq_set[i] & armed[i]) | (irq_status[i] & ~w1c_clear[i])`；
  set 优先。
- `w1c_clear[i] = wr_valid & wr_ready & (wr_addr == IRQ_STATUS) & wr_strb[0] & wr_data[i]`。
- `arm_count` 是全局 2-bit saturating counter：复位释放后从 0 开始；前两个 `aclk`
  沿只递增；第三个沿起 `arm_count==2`，每个 current `irq_sync_i[i]==0` 的 bit
  置 `armed[i]=1`；arming 使用 current `ff2`，不使用 next-state。
- `IRQ_ENABLE` 只参与 `irq_o`，不参与 `IRQ_STATUS` 置位/清除。

### 8.9 错误响应生成

错误解码全部在 `reg_block`，`axi_lite_slave` 只捕获 `wr_resp` / `rd_resp`。这样
`F-027` 的“地址错误优先于 RO 写错误”只在一个模块内判断，不会出现跨模块不一致。

| 条件 | `bresp` / `rresp` | `rdata` | 副作用 |
|---|---|---|---|
| 映射读 | `OKAY` | 寄存器值 | 无 |
| 映射 RW/W1C 写 | `OKAY` | N/A | 按 `wstrb` 更新 |
| 映射 RO 写 | `SLVERR` | N/A | 无 |
| 非对齐读/写 | `DECERR` | 0 | 无 |
| 未映射对齐读/写 | `DECERR` | 0 | 无 |
| 全零 `wstrb` 写 RW/W1C | `OKAY` | N/A | 无 |
| 全零 `wstrb` 写 RO | `SLVERR` | N/A | 无 |

- 解码顺序：先判断 `addr[1:0]!=0` 或 `addr[11:2]` 不在 8 个偏移内 → `DECERR`；
  否则再判断 RO 写 → `SLVERR`；否则 `OKAY`。
- `rresp` 不会出现 `SLVERR`；读错误只有 `DECERR`。
- 错误响应不改变 `IRQ_STATUS`、`IRQ_ENABLE` 或 `irq_o`（`F-047`）。

### 8.10 One outstanding 与 buffer 尺寸

| Buffer | 深度 | 位宽 | 为什么是这个深度 |
|---|---:|---:|---|
| AW 捕获 `awaddr_q` + `aw_pending_q` | 1 | 12 + 1 | AW 可先于 W 到达；捕获后 `awready=0`，同通道不允许第二个 AW |
| W 捕获 `wdata_q` / `wstrb_q` + `w_pending_q` | 1 | 32 + 4 + 1 | W 可先于 AW 到达；捕获后 `wready=0`，同通道不允许第二个 W |
| B 响应 `bresp_q` + `bvalid_q` | 1 | 2 + 1 | 只有 1 个写 outstanding；`bvalid` 保持到 `bready` |
| R 响应 `rdata_q` / `rresp_q` + `rvalid_q` | 1 | 32 + 2 + 1 | 只有 1 个读 outstanding；`rvalid` 保持到 `rready` |

- **没有 FIFO、没有 skid buffer。** 原因：同通道 1 outstanding；`reg_block` 每周期
  都能接受请求；响应通道是唯一瓶颈。增加 FIFO 只会增加面积和延迟，不会提高吞吐。
- AR 地址不需要单独捕获：`rd_data` 在 AR 握手沿组合产生并采进 `rdata_q`；AR
  握手后 `arready=0`，主机保持 `araddr` 直到 R 完成，但 `reg_block` 不再需要它。
- 如果未来支持多 outstanding/突发，必须增加 FIFO/skid buffer，并重新评估 S2。

---

## 9. 时钟、复位与 CDC

### 9.1 时钟

- 唯一时钟：`aclk`。
- 没有生成时钟、门控时钟、第二个时钟域。
- `awprot`/`arprot` 是同步输入，被忽略；不属于 CDC。

### 9.2 复位

| 项目 | 实现 |
|---|---|
| 复位源 | `aresetn`，低有效。 |
| 置位 | 异步；`reset_sync` 的两级触发器由 `aresetn` 异步清 0，`rst_ni` 立即为 0。 |
| 释放 | 同步；`aresetn=1` 后经过 2 个 `aclk` 沿，`rst_ni=1`。 |
| 扇出 | `rst_ni` 到 `axi_lite_slave`、`reg_block`、`sync2_ff`。 |
| 触发器复位 | 所有功能触发器使用 `rst_ni` 异步复位；复位值见 `regmap.yaml`。 |
| 输出复位 | `awready=wready=arready=0`、`bvalid=rvalid=0`、`bresp=rresp=0`、`rdata=0`、`irq_o=0`。 |
| 事务中止 | `aresetn` 在事务中置低：不产生 B/R；AW/W/AR 状态丢弃；寄存器副作用被复位值覆盖；主机在释放后重试。 |
| IRQ 复位 | `sync2_ff` 两级清 0；`ff2_q=0`、`armed=0`、`arm_count=0`；释放后重新 arming。 |

### 9.3 CDC 路径

| 路径 | 源 | 目的 | 结构 | 实例 | 延迟 | 约束 |
|---|---|---|---|---|---|---|
| IRQ 数据 | `irq_src_i[3:0]`（异步） | `aclk` 域 | 2FF 同步，`ff1 -> ff2`；边沿检测在 `reg_block` 用 `ff2`/`ff2_q` | `u_irq_sync : sync2_ff #(4)` | `ff2` 在输入高后 2 个采样变高；已 armed 时 raw high 到 status set 约 2–3 周期 | 两级之间无组合逻辑；`ASYNC_REG`；对 `d_i` 设 false path / max delay（S3 给出具体约束） |
| 复位释放 | `aresetn`（异步） | `aclk` 域 | 2FF reset synchronizer，异步置位、同步释放 | `u_reset_sync : reset_sync` | 释放延迟 2 个 `aclk` 沿 | 两级之间无组合逻辑；不用 false path 掩盖真实 CDC |
| 其他 | — | — | 不允许 | — | — | 结构检查：无其他 CDC/同步器/异步 FIFO |

### 9.4 RDC 规则

- 异步复位 `aresetn` 只进入 `u_reset_sync.arst_ni`；不直接复位任何功能触发器。
- `rst_ni` 只由 `u_reset_sync` 驱动；不得在其他地方生成复位。
- `irq_src_i` 只进入 `u_irq_sync.d_i`；不得在 top/`reg_block` 中直接使用原始
  `irq_src_i`。
- `sync2_ff` 两级之间、`reset_sync` 两级之间不得插入组合逻辑。
- 不允许多 bit 总线无握手/格雷码跨域；本设计只有 4-bit level 信号，逐 bit 2FF
  是允许的结构（每位独立 level，不需要位间一致性）。
- CDC 不能靠注释“处理”；必须有结构检查和 S4 的 formal/assertion 证据。

### 9.5 结构检查清单

S5/S6/S8 应能用脚本或 lint 检查：

1. 顶层只有一个时钟端口 `aclk`。
2. `irq_src_i` 的 fanout 只有 `u_irq_sync.d_i`。
3. `aresetn` 的 fanout 只有 `u_reset_sync.arst_ni`。
4. `rst_ni` 的 driver 只有 `u_reset_sync`；没有第二个复位源。
5. `u_irq_sync` / `u_reset_sync` 内部两级之间没有组合逻辑。
6. 没有其他 `always_ff` 使用 `irq_src_i` 或 `aresetn` 作为时钟/复位。
7. `irq_sync` 只从 `u_irq_sync.q_o` 来，`reg_block` 不使用原始 `irq_src_i`。

---

## 10. 数据流与时序

### 10.1 写路径

**同沿 AW+W：**

| 周期 | 事件 |
|---|---|
| T | `awvalid=wvalid=1`，`awready=wready=1`；AW/W 同沿握手；`wr_valid=1`；`wr_addr=awaddr`、`wr_data=wdata`、`wr_strb=wstrb`；`reg_block` 在 T 沿写寄存器；`axi_lite_slave` 在 T 沿采 `wr_resp` 到 `bresp_q`，置 `bvalid_q=1` |
| T+1 | `bvalid=1`，`bresp` 稳定；若 `bready=1`，B 握手；`awready=wready=0` |
| T+2 | `bvalid=0`，`awready=wready=1`；可接受下一笔写 |

**AW 先到：**

| 周期 | 事件 |
|---|---|
| T | AW 握手，`aw_pending_q=1`，`awready=0`；`wready` 仍为 1 |
| T+k | W 握手；`wr_valid=1`，`wr_addr=awaddr_q`，`wr_data=wdata`；T+k 沿写寄存器；T+k+1 `bvalid=1` |

**W 先到：** 对称；W 握手后 `w_pending_q=1`，`wready=0`；AW 到达时
`wr_valid=1`，`wr_addr=awaddr`，`wr_data=wdata_q`。

**背靠背吞吐：** 若 `bready=1` 且下一笔 AW/W 在 B 握手后立即可用，写副作用间隔
2 个周期（0.5 writes/cycle）。`perf_model.py` 的 `test_write_throughput` 验证
1000 笔写、`bready=1` 时吞吐 0.5、延迟 1。

### 10.2 读路径

| 周期 | 事件 |
|---|---|
| T | `arvalid=1`，`arready=1`；AR 握手；`rd_valid=1`，`rd_addr=araddr`；`reg_block` 组合产生 `rd_data`/`rd_resp`；`axi_lite_slave` 在 T 沿采 `rdata_q`/`rresp_q`，置 `rvalid_q=1`；`arready=0` |
| T+1 | `rvalid=1`，`rdata`/`rresp` 稳定；若 `rready=1`，R 握手；`arready=0` |
| T+2 | `rvalid=0`，`arready=1`；可接受下一笔读 |

**背靠背吞吐：** `rready=1` 时读响应间隔 2 个周期（0.5 reads/cycle）；模型
`test_read_throughput` 验证 1000 笔读、延迟 1。

### 10.3 同沿读写与 read-before-write

- 读数据路径只依赖 `rd_addr` 和当前寄存器状态；`wr_valid`/`wr_data`/`wr_strb`
  不进入读 mux。
- 同沿 AR 和写握手：`rd_data` 在 T 沿采到的是写副作用**之前**的值；写副作用在
  T 沿之后才改变状态。满足 `F-018`。
- 同沿 IRQ set/W1C clear：`IRQ_STATUS` 在 T 沿更新；`rd_data` 在 T 沿采到的是
  T 之前的 `IRQ_STATUS`；满足 read-before-event。
- 同沿 `STATUS` 读：`STATUS[0]` 用 `CTRL.ENABLE` 旧值，`STATUS[1]` 用 `irq_o`
  旧值；写 `CTRL`/`IRQ_ENABLE` 不影响该次读。

### 10.4 复位时序

| 事件 | 行为 |
|---|---|
| `aresetn` 下降 | `rst_ni` 异步为 0；所有状态/输出复位；READY=0；B/R=0；`irq_o=0` |
| `aresetn` 上升后第 1 个 `aclk` 沿 | `reset_sync.q1=1` |
| 第 2 个 `aclk` 沿 | `reset_sync.q2=1` → `rst_ni=1` |
| 第 2 个沿后的周期 | 空闲通道 READY=1；`arm_count=0` |
| 释放后第 1、2 个沿 | `arm_count` 0→1→2；不 arming |
| 释放后第 3 个沿 | `arm_count==2`；current `ff2[i]==0` 的 bit 置 `armed[i]=1` |

### 10.5 IRQ 时序

| 事件 | 行为 |
|---|---|
| raw `irq_src_i[i]` 高 | 第 1 个 `aclk` 采样进 `ff1`；第 2 个采样进 `ff2` |
| 已 armed，`ff2` 0→1 | `irq_set[i]=1`；下一个 `aclk` 沿 `IRQ_STATUS[i]=1`（raw high 到 status set 约 2–3 周期） |
| `IRQ_STATUS[i]=1`，`IRQ_ENABLE[i]=1` | `irq_o=1` 组合输出 |
| W1C 写 1 | `w1c_clear[i]=1`；若同沿 `irq_set[i]=1`，set 胜，`IRQ_STATUS[i]` 保持 1 |
| W1C 清除后源仍高 | `IRQ_STATUS[i]=0`，不再置位；必须先回低再出现新的 `ff2` 0→1 |
| 复位释放时 bit 高 | 该 bit 不 armed；其他 `ff2` 为低的 bit 正常 armed；该 bit 先低后高才可置位 |

---

## 11. 性能与资源预算（S3 必须遵守）

### 11.1 时钟与吞吐

| 项目 | 预算 |
|---|---|
| 时钟 | 单 `aclk`；无硬频率目标（A13）。 |
| 写吞吐 | 0.5 writes/cycle（每 2 个 `aclk` 1 次），`bready=1`、AW/W 背靠背。 |
| 读吞吐 | 0.5 reads/cycle（每 2 个 `aclk` 1 次），`rready=1`、AR 背靠背。 |
| 聚合吞吐 | 1W+1R 并发时 1.0 txn/cycle。 |
| 反压 | 每通道 `p/(1+p)`；无死锁。 |
| 突发 | 不支持；无 burst、无 ID。 |
| AW-W skew | 主机受限写吞吐 `1/(skew+2)`；从设备服务率仍为 0.5/cycle。 |

### 11.2 延迟

| 事务 | 延迟 |
|---|---|
| 写 | AW/W 较晚握手沿 → 寄存器副作用同沿；`bvalid` 下一周期；固定 1 cycle。 |
| 读 | AR 握手沿 → `rdata` 采样同沿；`rvalid` 下一周期；固定 1 cycle。 |
| B/R 稳定性 | VALID 为 1、READY 为 0 时，载荷保持不变。 |
| 等待状态 | 0。 |

### 11.3 Buffer 尺寸

见 8.10。S3 不得增加 FIFO 或 skid buffer，除非重新评估 S2 并确认不影响固定
1-cycle 响应。

### 11.4 关键路径

| 路径 | 起点 → 终点 | 估算组合级 | 备注 |
|---|---|---:|---|
| 读数据 | `araddr` → 地址解码 → 8:1 32-bit mux → `rdata_q` D | 4 LUT4 级 | **最长路径**；必须在 AR 握手沿前稳定 |
| 写数据 | `wdata`/`wstrb` → 字节合并 → 寄存器 D | 2–3 级 | 与 `wstrb` 组合 |
| W1C/set | `irq_sync`/`ff2_q` → edge detect → set-wins → `IRQ_STATUS` D | 2–3 级 | 同沿 set/clear 仲裁 |
| 响应 | `wr_addr`/`rd_addr` → 解码 → `wr_resp`/`rd_resp` → 响应捕获 | 2–3 级 | 与读解码共享 |
| READY | pending/bvalid/rvalid → AND → `awready`/`wready`/`arready` | 1 级 | 不依赖 VALID |
| `irq_o` | `IRQ_STATUS`/`IRQ_ENABLE` → AND-OR | 2 级 | 组合输出 |

**频率说明：** 任务不设频率目标，S2 不声称 timing closure。若后续出现硬频率目标，
先看读路径；把读 mux 流水化会把读延迟变成 2 cycles，违反 `F-017`，必须回 G1。
在 100 MHz（10 ns）的示意性假设下，4 级 LUT + 布线通常有裕量；这只是 sanity
check，不是承诺。

### 11.5 面积预算

| 项目 | 预算（B，综合前估算） |
|---|---:|
| FF | ~183（基线 181 + 2 接口余量） |
| LUT4 | ~320（范围 260–380，±20%） |
| 组合级 | 读路径 4 级；其他 ≤3 级 |
| 硬上限 | 无；若综合超出估算 20%，S5 记录并评估是否回 S2 |

面积不是硬约束。A 的估算约 181 FF / 300 LUT4；如果面积变成硬上限（例如
<300 LUT4 或 <180 FF），A 重新进入候选。

---

## 12. 错误处理

错误处理全部在 `reg_block` 的地址解码/响应逻辑中完成；`axi_lite_slave` 只负责
捕获和保持响应。这样 `F-027` 的优先级只在一个模块内实现。

| 条件 | 响应 | `rdata` | 副作用 | 需求 |
|---|---|---|---|---|
| 映射读 | `OKAY` | 寄存器值 | 无 | `F-025` |
| 映射 RW/W1C 写 | `OKAY` | N/A | 按 `wstrb` | `F-024`、`F-036`、`F-038` |
| 映射 RO 写 | `SLVERR` | N/A | 无 | `F-023` |
| 非对齐读/写 | `DECERR` | 0 | 无 | `F-021` |
| 未映射对齐读/写 | `DECERR` | 0 | 无 | `F-022` |
| 全零 `wstrb` 写 RW/W1C | `OKAY` | N/A | 无 | `F-024`、D-14 |
| 全零 `wstrb` 写 RO | `SLVERR` | N/A | 无 | `F-023`、D-14 |
| 错误响应 | 只影响本事务 | 0（读） | 不改 IRQ | `F-047` |

- 解码优先级：`addr[1:0]!=0` 或未映射 → `DECERR`；否则 RO 写 → `SLVERR`；
  否则 `OKAY`。
- `rresp` 只有 `OKAY`/`DECERR`；`bresp` 可以是 `OKAY`/`SLVERR`/`DECERR`。
- 不驱动 `2'b01`。
- 写错误不产生寄存器副作用；读错误不改变状态；错误不改变 `IRQ_STATUS`、
  `IRQ_ENABLE` 或 `irq_o`。

---

## 13. 验证策略（架构级）

### 13.1 方法分层

| 目标 | 方法 | 关键属性/场景 |
|---|---|---|
| `sync2_ff` | 结构检查 + 小型 formal | 两级触发器；级间无组合逻辑；`q_o` 比 `d_i` 延迟 2 个 `clk_i` 沿；复位清 0 |
| `reset_sync` | formal | `arst_ni=0` 异步拉低 `rst_ni`；释放后恰好 2 个沿拉高；无毛刺；不依赖 `clk_i` 翻转即可置位 |
| `axi_lite_slave` | block-level formal | 无提前/重复 B/R；B/R 载荷在 READY 前稳定；READY 不组合依赖 VALID；同通道 1 outstanding；AW/W 任意顺序；固定 1-cycle 响应；复位中止事务且不响应 |
| `reg_block` | block-level formal | 地址解码 one-hot/穷举；错误优先级；RO 写 `SLVERR`；字节选通；W1C 只清不置；set-wins；粘滞状态；屏蔽状态仍置位；`irq_o` 公式；per-bit arming/arm_count；读 mux；read-before-write |
| top 集成 | formal + 定向/随机 TB | 端到端 AXI 协议；`irq_src_i` 只经 `u_irq_sync`；复位/READY；同沿读写；错误响应；无额外 CDC |
| CDC | 结构 lint/脚本 | 9.5 的 7 条检查；`ASYNC_REG`；无组合逻辑级间路径 |

### 13.2 Block-level formal 目标

`axi_lite_slave`（约 11 条）：

1. 复位期间 READY=0、BVALID=RVALID=0。
2. READY 不组合依赖 VALID（结构/formal）。
3. BVALID 只能在同一次事务的 AW 和 W 都握手后置 1。
4. RVALID 只能在 AR 握手后置 1。
5. 每个被接受的写恰好一个 B；每个被接受的读恰好一个 R。
6. BVALID 在 BREADY 前保持；BRESP 稳定。
7. RVALID 在 RREADY 前保持；RDATA/RRESP 稳定。
8. 响应未完成时同通道不接受第二个请求。
9. 固定延迟：BVALID/RVALID 在较晚握手后的第一个周期为 1。
10. 复位中止事务且不产生 B/R。
11. AW/W 任意顺序都能正确配对；同沿到达只产生一个写请求。

`reg_block`（约 15 条）：

1. 8 个映射偏移解码 one-hot；其他对齐地址未映射。
2. 非对齐/未映射 → `DECERR`，读数据 0，无副作用。
3. 地址错误优先于 RO 写 `SLVERR`。
4. RO 写 → `SLVERR`，值不变。
5. RW 写按 `wstrb` 逐字节更新。
6. `CTRL`/`IRQ_ENABLE` 只有 lane 0 影响已实现位。
7. 保留位读 0、写忽略。
8. W1C 只能清除，不能置位；lane 0 之外无效。
9. 同沿 set-wins。
10. `IRQ_STATUS` 粘滞，读不清除。
11. 屏蔽状态仍置位；`irq_o` 公式正确。
12. per-bit arming：高穿复位只阻止该 bit；current `ff2` 低才 armed；第三个沿采样。
13. `ff2_q` 边沿检测，不在 raw/ff1 上检测。
14. 读 mux 对 8 个寄存器/保留位/错误地址正确。
15. 读路径不依赖写请求（read-before-write）。

top 集成（约 8 条）：

1. 端到端 AXI 协议（同 `axi_lite_slave`，但接真实 `reg_block`）。
2. `irq_src_i` 到 `reg_block` 只经过 `u_irq_sync`。
3. 复位释放 2 个沿；READY 窗口正确。
4. 同沿读写 read-before-write。
5. 同沿 IRQ set 与 W1C clear set-wins。
6. 错误响应与 IRQ 隔离。
7. 无额外 CDC/同步器。
8. `irq_o` 等于 `|(IRQ_STATUS & IRQ_ENABLE)`，`STATUS[1]` 一致。

### 13.3 定向/随机 TB

- **定向：** 复位值（含 `ID=0x4158_494C`、`VERSION=0x0001_0000`）；8 个寄存器
  读写；16 种 `wstrb`；RO 写；非对齐/未映射；全零 strobe；AW 先到/W 先到/同沿；
  B/R 反压；同地址读写同沿；`CTRL.ENABLE` 不门控；IRQ 高穿复位、per-bit
  arming、屏蔽状态、W1C 保持高、set-wins；事务中复位。
- **随机：** 受约束随机 AXI 事务 + `bready`/`rready` 随机 + `irq_src_i` 随机；
  scoreboard 对比 `model.py`；固定 seed；覆盖 AW/W 顺序、响应反压、错误类型、
  IRQ arm 状态、W1C/set 竞态。
- **Scoreboard：** 复用 S1 `model.py` 的寄存器事务级 API；IRQ 用
  `sample_irq_src()` 每周期采样。模型不建模 AXI 周期级握手，TB 需自己加 AXI
  断言/时序检查；模型限制见 `spec.md` 10.2。
- **覆盖：** 从 `F-001`…`F-054` 派生，不从 RTL 派生；重点 cross：AW/W 顺序 ×
  BREADY、AR/R × RREADY、错误类型 × 访问类型、IRQ arm 状态 × 源电平、
  W1C × set 同沿、复位 × 事务阶段。

### 13.4 Formal 假设

- 主机合规（A1）：VALID/载荷在 READY 前稳定；复位期间不驱动 VALID。
- 环境不驱动 X；`irq_src_i` 是任意异步 level，formal 中作为自由输入。
- 复位序列合法；`aresetn` 异步断言，释放后至少 2 个 `aclk` 沿才开始事务。
- 不假设“`irq_src_i` 不会在时钟沿变化”之类会掩盖 CDC 问题的条件；CDC 属性
  应按异步输入处理。
- S4 审核假设，禁止把要证明的性质假设掉。

### 13.5 CDC 结构检查

- 9.5 的 7 条清单作为 lint/脚本检查项。
- `sync2_ff` / `reset_sync` 两级之间不能有组合逻辑；`ASYNC_REG` 属性仅辅助
  综合，不替代结构检查。
- 检查 `irq_src_i` 没有 fanout 到 `reg_block` 或 `axi_lite_slave`；检查
  `aresetn` 没有直接复位功能触发器。
- 检查没有第二个时钟端口、没有异步 FIFO、没有其他同步器实例。

### 13.6 实现子集与工具链

- 语言：SystemVerilog-2012；扁平端口，不使用 SV `interface`/`modport`；不使用
  class、动态分配或仿真专用构造。
- 结构：`always_ff` / `always_comb`、`parameter`、`generate for`；`sync2_ff`
  用 `parameter int WIDTH` 参数化；所有组合路径完整赋值，避免 latch。
- 工具链：Verilator lint、Yosys synth、SymbiYosys/sby formal、cocotb TB；SVA
  子集必须同时兼容 Verilator 仿真和 Yosys 形式。
- `(* ASYNC_REG = "TRUE" *)` 是综合属性；工具不支持时忽略，不影响功能；CDC
  结构检查不依赖该属性。
- 复位：异步置位、同步释放；不使用 `initial` 块生成可综合逻辑；不使用
  仿真专用延迟。
- 该子集覆盖 `sync2_ff`、`reset_sync`、`axi_lite_slave`、`reg_block` 和 top，
  B 方案可在 OSS CAD Suite 中实现和验证。

---

## 14. 风险与缓解

| 风险 | 影响 | 缓解 | Owner | 触发/证据 |
|---|---|---|---|---|
| 内部写请求被实现成寄存后的脉冲 | 写延迟变 2 cycles，违反 `F-017` | 8.6 契约 + top formal 固定延迟属性 + 定向同沿/先到测试 | microarchitect / rtl-designer | S3 评审；S6 定时检查 |
| 读 mux 关键路径在硬频率下不收敛 | 需要流水化，读延迟变 2 cycles，违反 G1 | 无硬频率目标；若出现目标，回 S2/G1；S3 timing.md 记录路径 | arch-explorer / microarchitect | S3 timing；S5 synthesis |
| 复位/READY gating 错误 | 复位期间接受请求或产生响应 | `reset_sync` 契约 + formal + 事务中复位定向测试 | rtl-designer / verif | S6 formal/TB |
| `irq_src_i` 被旁路或增加第三级 | CDC/IRQ 语义错误 | 9.5 结构检查 + top formal + code review | rtl-designer / signoff | S5 lint；S8 审计 |
| 误用 `sync2_ff` 做复位同步 | 释放时序错误/异步释放 | 独立 `reset_sync`；8.5 契约；评审检查 | rtl-designer | S3/S5 review |
| IRQ arming 边界（高穿复位、per-bit）漏测 | 漏中断/多中断 | block formal + `model.py` 对比 + 定向测试 | verif | S4/S6 覆盖 |
| 形式假设过强 | 掩盖真实 bug | S4 假设评审；CDC 属性按异步输入；禁止假设掉待证性质 | verif-planner | S4 formal.yaml |
| 面积估算偏差 >20% | 选型依据减弱 | S5 综合报告；超过 20% 记录并评估 A/C | rtl-designer / signoff | S5/S8 |
| 未使用的 `awprot`/`arprot` 产生 lint 噪声 | lint 不干净 | 显式 unused sink 或 waiver；不增加功能逻辑 | rtl-designer | S5 lint |
| 未来增加多 outstanding/突发 | 当前 buffer/响应结构不够 | 回到 S2；增加 FIFO/skid buffer 和协议扩展 | arch-explorer | 需求变更 |

---

## 15. 交接给 S3

S3 必须从本文档开始，但仍需阅读 `spec.md` 获取完整功能细节。S3 的
`microarch.md`、`fsm.md`、`timing.md`、`coding_plan.md` 应至少覆盖：

1. `axi_lite_slave` 的写通道 FSM：IDLE / AW_PENDING / W_PENDING / B_PENDING
   （或等价状态编码），非法状态恢复，同沿 AW+W 优先级。
2. 读通道 FSM：IDLE / R_PENDING；`arready = rst_ni & ~rvalid_q`。
3. `reg_block` 的地址解码 one-hot、读 mux、写副作用、W1C/set-wins、
   `arm_count`/`armed` 的精确 always_ff 代码计划。
4. `sync2_ff` / `reset_sync` 的精确两级触发器实现和属性。
5. 8.6 的内部同周期请求契约：`wr_valid` 组合生成、`rd_data` 组合读、
   `wr_ready`/`rd_ready` 恒 1；不得改成寄存请求。
6. 关键路径表：读地址→解码→8:1 mux→`rdata_q`；写字节合并→寄存器 D；
   W1C/set→`IRQ_STATUS` D。
7. 验证钩子：为 block-level formal 暴露的必要内部信号/断言点；不要为了验证
   改变功能。

S3 不得改变：

- 顶层端口列表、寄存器映射、响应编码、错误优先级。
- 固定 1-cycle 响应、每通道 2-cycle 服务率、1W+1R outstanding。
- 两条 CDC 路径的数量和位置；`irq_src_i` 2FF 在 top，边沿/arming 在
  `reg_block`。
- `sync2_ff` / `reset_sync` 的 2FF 结构和释放延迟。

如果 S3 发现上述任何一项必须改变，停止并回到 S2；涉及接口/寄存器/响应策略的
变更回到 G1。

---

## 16. 需求追踪（模块级）

| 需求组 | 主要模块 | 验证钩子 |
|---|---|---|
| `F-001`、`F-002`、`F-009`、`F-050` | top + `sync2_ff` + `reset_sync` | 端口/单时钟/CDC 结构检查；lint |
| `F-003`、`F-005`、`F-006`、`F-052` | `reset_sync` + `axi_lite_slave` + `reg_block` | reset formal；事务中复位定向测试 |
| `F-004`、`F-028`…`F-040` | `reg_block` | 寄存器 formal/TB；复位值；字节选通；W1C |
| `F-007`、`F-010`…`F-019`、`F-046` | `axi_lite_slave` + top | AXI 协议 formal；稳定性/固定延迟断言 |
| `F-008` | top / `axi_lite_slave` | PROT 遍历 TB；结构上不参与逻辑 |
| `F-020`…`F-027`、`F-047`、`F-049` | `reg_block` | 解码/错误 formal；地址扫描 TB |
| `F-041`…`F-045`、`F-048`、`F-051`、`F-053`、`F-054` | `reg_block` + `sync2_ff` | IRQ formal；`model.py` 对比；定向 IRQ 测试 |

---

## 17. 参考

- `../S1_spec/spec.md`（G1 契约，`F-001`…`F-054`）
- `../S1_spec/regmap.yaml`
- `../S1_spec/model.py`（事务级参考模型）
- `../S1_spec/open_questions.md`（D-01…D-26）
- `../S0_intake/task_brief.md`
- `decision.md`、`grill.md`、`perf_model.py`
- `evidence/perf_model_selftest.log`
