# Agent 工作流效果评价：以 SPI_MASTER 为样本

## 1. 评价对象

评价对象是 **S0-S8 RTL 设计/验证 agent 工作流**，不是 SPI_MASTER 这个模块本身。

- 样本：`SPI_MASTER`（greenfield，APB3、单 CS、8-bit、4 模式、16 深 FIFO、中断、loopback）
- 辅助样本：`SPI_MASTER_VLG`（Verilog-2001 派生，验证复用与端口能力）
- 证据：两个任务的 manifest、gate、回归、formal、coverage、签核报告

## 2. 工作流结构

```text
S0 受理 -> S1 规格 -> G1 -> S2 架构 -> S3 微架构 -> G2
        -> S4 验证计划 -> G3 -> S5 RTL -> S6 TB -> S7 调试 -> S8 签核 -> ACCEPT
```

| 阶段 | Owner | 关键产物 | 人工 gate |
|---|---|---|---|
| S0 | orchestrator | task.yaml、task brief | 无 |
| S1 | spec-modeler | spec、regmap、model、open questions | G1 |
| S2 | arch-explorer | architecture、decision、perf model | 无 |
| S3 | microarchitect | microarch、FSM、timing、coding plan | G2 |
| S4 | verif-planner | vplan、coverage、formal、signoff contract | G3 |
| S5 | rtl-designer | RTL | 无 |
| S6 | tb-engineer | TB、scoreboard、断言、回归 | 无 |
| S7 | debug-engineer | triage、failures、patches | 无 |
| S8 | signoff-auditor | signoff、evidence、tool report、deliver | ACCEPT |

契约：每个阶段一个 `manifest.yaml`，输出带 sha256；gate 前必须有 review report；`rtlctl gate` 只能由人执行。

## 3. SPI_MASTER 结果

| 指标 | 结果 |
|---|---|
| 需求 | 48 条 `F-xxx` |
| 验证 feature / scenario | 39 VF / 67 VS |
| 功能覆盖 / 交叉覆盖 | 33 VC（217 bins）/ 11 CX（104 bins） |
| Formal | 19 properties，24/24 sby runs |
| 回归 | 38 directed + 120 seeds = **638/638** |
| 功能/交叉覆盖闭合 | **217/217**；**102/104 + 2 approved waivers** |
| 代码覆盖 | line **99.0%**，toggle **92.1%** |
| RTL 规模 | 5 模块，896 行 SV，385 FF，1712 cells |
| RTL bug | S5 之后 **0 个** |
| TB/harness 问题 | 6 类，均在 S6 内定位并修复 |
| Gate | G1/G2/G3/ACCEPT 全部批准 |

VLG 辅助样本：5 个 `.v`、385 FF/1712 cells 与 SV 完全一致；638/638、24/24、覆盖相同；Icarus smoke 与 strict `-g2001` 编译通过；ACCEPT 已批准（2026-12-10）。

## 4. 分维度评价

| 维度 | 评分 | 依据 |
|---|---|---|
| 设计正确性 | **A** | 0 RTL bug 逃逸；FSM/CS/FIFO/IRQ 由定向 + formal 双覆盖 |
| 验证强度 | **A** | 638/638、19 formal、217/217、line 99/toggle 92.1 |
| 可追溯性 | **A-** | F→VF→evidence 完整；vplan 的 `VS-*.log` 路径有漂移，S8 手工映射 |
| 流程纪律 | **B+** | gate/review/哈希齐全；G1/G2 缺独立 review report，存在手工元数据修正 |
| 效率 | **B-** | TB 侧返工 6 类；DIV=65535 用例约 80 s；VLG 纯复用仍需 3 个继承 gate |
| 复用性 | **B** | S1-S4 复用成功；TB 靠复制，继承 gate 靠脚本 |
| 工具化 | **B** | rtlctl 稳定；input hash 语义、易变日志、iverilog wrapper 仍有坑 |
| 可用性 | **B+** | 文档、语言选择、grilling 已补齐；quickstart/package 自检是 v0.2 新增 |

## 5. 工作流真正证明了什么

1. **文件即契约有效**：阶段交接不靠聊天，靠 manifest + hash + gate。
2. **验证前置有效**：48 条需求在 S4 被拆成 39 VF/67 VS/19 FP，S6 按计划执行，没有“写到哪测到哪”。
3. **形式与仿真互补**：19 个 formal 抓住了 FSM/FIFO/W1C/IRQ 等控制不变量；仿真覆盖了数据通路和协议时序。
4. **分工有效**：spec/arch/microarch/vplan/RTL/TB/signoff 的 owner 没有互相越界；跨阶段问题以 open question 或 blocker 形式回流。
5. **签核可审计**：S8 能独立重跑并核对 143/143 个输出哈希，交付包可校验。

## 6. 工作流真正暴露了什么

1. **流程正确但偏重**：SPI_MASTER 需要 4 个人工 gate；VLG 纯复用仍要 3 个继承 gate。这是 v0.2 W-01 的直接动因。
2. **手工记账不可靠**：coverage.log/xml、G1 拼写、S8 manifest 在批准后被刷新，都会让哈希失配。这不是设计问题，是 input/output 语义问题（W-02/W-03/W-06）。
3. **证据路径会漂移**：S4 写了 `VS-*.log` 和 `assertions_*.log`，S6 实际没有这些文件；S8 只能手工映射（W-04）。
4. **复用仍靠复制**：VLG 的 TB 是整套复制；DUT profile 是 Makefile 约定，不是工作流一等公民（W-09）。
5. **工具链坑发现太晚**：OSS iverilog wrapper 到 S5/S8 才暴露（W-10）。
6. **单模块样本的局限**：没有多时钟/CDC、SoC 集成、DFT、STA、软件协同、长时间随机回归；不能据此宣称“任意 SoC 规模可用”。

## 7. 结论

**SPI_MASTER 的设计效果足以证明这套工作流“能产出正确、可验证、可签核的 RTL”，但不能证明它“高效、轻量、可大规模复用”。**

- 设计与验证质量：**A**，可以作为方法论的正面证据；
- 流程效率与复用：**B-/B**，是 v0.2 的主要改进空间；
- 工作流的价值不在“agent 写了多少行”，而在“每个结论都有 owner、证据和 gate”。

## 8. 与 v0.2 的映射

| 评价发现 | v0.2 动作 |
|---|---|
| 继承 gate 重复 | W-01 gate inheritance |
| input/gate 自引用、手工哈希 | W-02 input/context 语义 |
| 易变日志进 outputs | W-03 stable/volatile evidence |
| evidence 路径漂移 | W-04 `rtlctl trace` |
| review 非强制 | W-05 review 必填 |
| 元数据手工修正 | W-06 `rtlctl amend` |
| 语言/模板/上手成本 | W-07/W-08 + quickstart + 模板矩阵 |
| TB 复制、DUT profile | W-09 复用 harness |
| 工具链晚发现 | W-10 `toolcheck --deep` |

v0.2 完成后，评价标准应改为：**新任务在无 SPI 文件的情况下，能按 quickstart 走完 S0-S8，且不需要手工改哈希或补 gate。**
