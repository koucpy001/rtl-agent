# RTL Agent 设计方法论

> 版本：v0.1  
> 适用范围：数字前端 block 级 RTL 设计与验证，v1 以单时钟域模块为样板。  
> 工程根目录：当前工作区（见 `README.md`）。

## 1. 这套方法论解决什么问题

拿到一个 RTL 设计任务后，最常见的低效不是“写代码慢”，而是：

- spec 没冻结就开写，接口和寄存器反复改；
- 微架构决策没有记录，调试时没人说得清为什么这样设计；
- 验证计划跟着 RTL 走，测试只覆盖“已经实现的”，漏掉“应该实现的”；
- agent 之间靠对话交接，上下文漂移，产物不可审计；
- 卡住时悄悄改测试、放宽断言、跳过 gate，最后报告全绿。

这套方法论用**阶段 + 文件契约 + 人工 gate + 脚本硬校验**把这五类问题变成流程约束。

## 2. 核心原则

1. **先冻结问题，再冻结方案。** G1 冻结 spec，G2 冻结微架构，G3 冻结验证计划；之后任何接口/寄存器变更都要回到 G1。
2. **文件即契约。** 每个阶段只通过固定目录和 manifest 交接；聊天记录不是契约。
3. **单一写者。** 每个文件只有一个 owner；调试角色产出 patch，不直接改别人的文件。
4. **验证计划先于 RTL。** Vplan 从 spec 的需求 ID 派生，不从 RTL 模块派生。
5. **证据优先于结论。** 签核不看“感觉覆盖了”，看每条 must-pass 是否有可复现证据。
6. **阻塞是一等状态。** 遇到歧义、工具失败、连续修复失败，写 blocker 并停，不绕过。
7. **gate 只能由人批。** agent 可以把阶段置为 `ready_for_review`，不能置为 `approved`。

## 3. 主链 S0-S8

| 阶段 | 名称 | Owner | 核心产物 | Gate |
|---|---|---|---|---|
| S0 | 任务受理与分类 | rtl-orchestrator | 任务类型、范围、约束、DoD、设计访谈 | 无 |
| S1 | 规格建模 | spec-modeler | spec、regmap、行为模型、未决问题 | G1 |
| S2 | 架构探索 | arch-explorer | 方案对比、性能预算、选型结论 | 无 |
| S3 | 微架构设计 | microarchitect | 框图、FSM、时序预算、编码计划 | G2 |
| S4 | 验证计划 | verif-planner | vplan、覆盖模型、形式目标、签核标准 | G3 |
| S5 | RTL 实现 | rtl-designer | `rtl/core/`（旁路：`hls_gen/`、`ip_wrap/`） | 无 |
| S6 | 验证环境实现 | tb-engineer | TB、driver、scoreboard、断言、回归 | 无 |
| S7 | 回归与调试 | debug-engineer | 失败分类、根因、patch、修复记录 | 无 |
| S8 | 签核与交付 | signoff-auditor | lint/综合检查、覆盖报告、交付视图 | ACCEPT |

### 旁路

| 入口 | 触发 | 处理 |
|---|---|---|
| HLS | S0 分类为 `hls`，或 S2 判定适合 HLS | hls-engineer 产出接口/pragma/co-sim 契约；生成 RTL 后仍走 S5-S8 |
| IP 复用 | S0 分类为 `ip_reuse` | ip-integrator 产出 inventory/wrapper/适配计划；wrapper 走 S5-S8 |
| 存量优化 | S0 分类为 `legacy` | debug-engineer 先建基线，再走 S1-S8 的增量修改 |

v1 中 HLS/IP 旁路只到“契约 + 方法 + 模板”，不跑真实工具；SPI 样板走手写 RTL 主链。

### S0 设计访谈

新任务在 task brief 和设计文档语言确认后，由 `design-interviewer` 访谈用户：

- 使用内置 `grilling` 的一次一个问题方式，以及 `rtl-design-interview` 的 RTL
  意图问题库；
- 所有回答写入 `S0_intake/interview.md`，稳定 ID 为 `DI-xxx`；
- 每行必须有 Decision；`resolved` 才能进入 S1，未决项用 `open` 并同步到 S0
  manifest 的 `open_questions`，豁免必须有人和理由；
- 访谈不替代 S1-S4 的 `grill.md`；后者继续由各阶段 owner 维护；
- `rtlctl review` 在 G1/G2/G3 检查访谈记录已 resolved/waived，且问题数不少于
  `review_policy.design_interview_min_questions`（默认 5）。

访谈的目标是确认“用户真正想要的设计方向”，不是审问实现细节；问题必须可能改变
需求、假设、决策、风险或证据路径。

### 首次使用：subagent 模型分配

工作流不假设所有 subagent 都继承同一个模型。首次在一个工作区使用时：

- `rtl-orchestrator` 检查 `python3 -m rtlctl models --status`；
- 如果 `unassigned`，加载 `rtl-model-assignment` skill；
- `rtlctl models` 从 `opencode models` 读取当前可用模型，按角色给出推荐
  （reasoning / coding / balanced / contract）；
- 用户确认、逐个修改或跳过；工具不会静默分配；
- 选择写入本地 `.opencode/opencode.json` 的 `agents.<id>.model`，以及
  `.opencode/model-assignments.json`；两者 gitignore，不提交；
- 后续要换模型，用户说“reassign models”或再次加载该 skill 即可。

模型分配是“用户决定、工具推荐”，不是自动选型。provider 访问、预算和可用性
因机器而异，所以不把模型选择写进仓库或 gate 产物。

## 4. Gate 规则

### G1 规格冻结

- 每条需求有稳定 `F-xxx` ID 和来源；
- 接口信号有方向、位宽、时钟/复位域、协议规则；
- 寄存器映射无重叠、无隐藏 reserved 位；
- 未决问题要么解决，要么由人明确豁免；
- 行为模型可运行，并声明周期精度限制。

### G2 微架构冻结

- 每个 `F-xxx` 映射到模块和验证 hook；
- 每个 FSM 有合法状态集、非法状态恢复；
- 每个 FIFO 有深度、阈值、溢出/下溢行为；
- 时序预算是估算，但假设明确；
- 接口与 G1 一致；不一致必须回到 G1。

### G3 验证计划冻结

- 每个 `F-xxx` 至少映射一个 `VF-xxx`；
- 每个 `VF-xxx` 有场景、断言、形式目标或分析；
- 每个 must-pass 有证据路径；
- 回归分层、seed 策略、签核硬底线明确；
- 覆盖模型从 spec 派生，不从 RTL 派生。

### ACCEPT 交付验收

- G1/G2/G3 均已批准；
- 回归 0 失败、断言 0 失败、lint 0 error；
- 综合无 latch、多驱、悬空；
- 关键形式属性通过，或降级理由充分；
- 覆盖率缺口有报告，豁免有人批准；
- `deliver/` 自包含，集成说明完整。

### 每次 gate 前的审核

- `gate-reviewer` 运行 `python -m rtlctl review <task> <gate>`；
- 生成 `flow/tasks/<task>/reviews/<gate>-review.md`，含确定性检查、开放问题/waiver、证据路径、残余风险和 PASS/FAIL 建议；
- `FAIL` 报告必须打回 owner，不能进入 gate；
- 人批准时带上 `--review-report reviews/<gate>-review.md`，`gates.yaml` 记录报告路径和 sha256；
- 报告是证据，不是批准；gate 仍然 human-only。
- `rtlctl gate` 默认要求 review report；只有显式 `--allow-no-review "<reason>"` 才能例外，reason 写入 `gates.yaml`。

### Gate 继承

派生任务可在 `task.yaml` 声明：

```yaml
inherits:
  - from: SOURCE_TASK
    gates: [G1, G2, G3]
    stages: [S1_spec, S2_arch, S3_microarch, S4_vplan]
```

人确认复用范围后，由 orchestrator 运行 `python -m rtlctl inherit <task>`。规则：

- 只有 G1/G2/G3 可以继承，ACCEPT 必须人工批准；
- 源 gate 必须 `approved`，且源 manifest/review 哈希与批准记录一致；
- `inherited` 在 gate 顺序检查中等价于 `approved`；
- 源文件变化或派生任务改接口/寄存器/微架构/must-pass 范围时继承失效，必须回到对应 gate；
- `validate` 会把 stale inheritance 报错，`review` 为 inherited gate 生成继承报告。

### 输入、上下文与证据

- `inputs`：不可变输入，记录 sha256；S8 审计用于发现漂移。
- `context`：可变记录（`task.yaml`、`gates.yaml`），只检查存在性，不记录哈希。
- `outputs`：稳定产物，记录 sha256；复跑不应改变。
- `evidence`：运行日志、波形、coverage.dat、工具 stdout，只检查存在性。
- 新任务启用 `review_policy.strict_evidence: true`，`validate` 拒绝把 `.log/.vcd/.fst/.xml` 等易变文件放进 `outputs`。

## 5. 产物与契约

### 目录

```text
flow/tasks/<TASK>/
  task.yaml
  gates.yaml
  report.md
  reviews/
  S0_intake/
  S1_spec/
  S2_arch/
  S3_microarch/
  S4_vplan/
  S5_rtl/
  S6_tb/
  S7_debug/
  S8_signoff/
```

每个阶段目录有且只有一个 `manifest.yaml`；owner 只能写自己的阶段目录。S5 的旁路产物在 `S5_rtl/hls/`、`S5_rtl/ip/`、`rtl/hls_gen/`、`rtl/ip_wrap/` 下，由对应旁路 agent 拥有。

### Manifest 必填字段

`task`、`stage`、`owner`、`status`、`gate`、`version`、`created_at`、`updated_at`、`inputs`、`outputs`、`assumptions`、`open_questions`、`evidence`、`blockers`。

### 语言策略

`task.yaml` 的 `doc_language` 决定产物语言：

| 字段 | 默认 | 范围 |
|---|---|---|
| `design` | **用户在 S0 回答（必填，无默认）** | S0-S8 设计产物：spec、architecture、microarch、vplan、signoff、evidence |
| `workflow` | `en`（固定） | subagent、skills、模板、CLI 等工作流文档 |
| `code` | `en` | 标识符、注释、日志、commit message |
| `review` | `en` | gate 审核报告 |
| `user_facing` | 跟随 `design` | README、验收结论、集成说明 |

- S0 必须先询问用户 `design` 语言（`zh-CN` 或 `en`），再用 `rtlctl init --doc-language ...` 记录；没有默认值，缺少该参数会报错。确认前不要开始 S1。
- 中文设计项目使用根模板；英文项目使用 `flow/templates/en/`。
- 旧任务没有该字段时沿用英文产物，不重写已签核证据。
- YAML 键、稳定 ID（`F-`/`VF-`/`VS-`/`VC-`/`FP-`）和信号/寄存器名始终英文。

### 状态机

```text
draft -> in_progress -> ready_for_review -> approved
                         |                    |
                         +-> blocked ---------+
```

- `approved` 只能由人通过 `rtlctl gate` 设置（S0 除外）。
- `blocked` 必须带 blocker：现象、已尝试、候选原因、需要谁决策。
- `superseded` 用于保留历史版本，不删除旧产物。

### 交付视图

签核后由 signoff-auditor 把 RTL、TB、register map、集成说明汇总到 `deliver/<TASK>/`。工作区保留阶段目录，便于审计和回滚。

## 6. Agent 组织与权责

| Agent | 阶段 | 写权限 | 关键约束 |
|---|---|---|---|
| rtl-orchestrator | S0、路由 | `S0_intake/`、`task.yaml` | 不写设计文件；不批 gate |
| design-interviewer | S0 访谈 | `S0_intake/interview.md` | 只问不答；不改 spec/RTL/TB |
| spec-modeler | S1 | `S1_spec/` | 不写 RTL/TB；接口变更走 G1 |
| arch-explorer | S2 | `S2_arch/` | 不写 RTL；选型必须有量化依据 |
| microarchitect | S3 | `S3_microarch/` | 不写 RTL；接口与 G1 一致 |
| verif-planner | S4 | `S4_vplan/` | 不写 TB；must-pass 变更走 G3 |
| rtl-designer | S5 | `S5_rtl/rtl/core/` | 不改 spec/TB；接口变更阻塞 |
| hls-engineer | S5 旁路 | `S5_rtl/hls/`、`rtl/hls_gen/` | v1 只做契约 |
| ip-integrator | S5 旁路 | `S5_rtl/ip/`、`rtl/ip_wrap/` | 不改 upstream IP |
| tb-engineer | S6 | `S6_tb/` | 不改 RTL；失败带 seed/waveform |
| debug-engineer | S7 | `S7_debug/` | 只出 patch；不改 RTL/TB |
| signoff-auditor | S8 | `S8_signoff/`、`deliver/` | 只审计；不修设计 |

### 权限

- 读：全工程；
- 写：仅 owner 目录；
- shell：仅 `rtlctl` 只读/状态命令、`make`、仿真/lint/形式工具、git 只读命令；
- 网络：禁止；
- 子 agent：仅 orchestrator 可发起；
- gate：任何 agent 都不能执行 `rtlctl gate`。

## 7. 验证策略

### 分层

| 错误类型 | 首选手段 |
|---|---|
| 已知边界、模式组合 | 定向用例 |
| 并发、背压、时序交错 | 受约束随机 + scoreboard |
| 局部协议不变量 | SVA 断言 |
| 握手/溢出/死锁/仲裁 | 有界形式证明 |
| 吞吐、延迟 | 参考模型 + 性能分析 |

### 设计拷问

S1-S4 是设计讨论和方案确认阶段，也是最便宜的错误发现点。每个阶段在
`ready_for_review` 前用 `rtl-design-grilling` 跑一遍问题清单：

| 阶段 | 拷问重点 | 产物 |
|---|---|---|
| S1 | 需求歧义、接口、寄存器、复位/错误、假设 | `grill.md` |
| S2 | 方案空间、性能/面积假设、被否方案、重评估条件 | `grill.md` |
| S3 | FSM 非法态、FIFO 边界、同周期优先级、时序、验证钩子 | `grill.md` |
| S4 | must-pass 范围、覆盖 bin、形式假设、证据路径、waiver | `grill.md` |

S0 的 `design_interview` 先确认用户意图；S1-S4 的 `grill.md` 再确认阶段技术
决策。`task.yaml` 的 `review_policy.design_grilling: true` 时，gate review 会检查
`grill.md` 是否存在；`review_policy.design_interview: true` 时，G1/G2/G3 还会
检查 `S0_intake/interview.md` 的所有行已 resolved/waived。未决问题必须同时进入
`open_questions`，不能静默选择。
人工也可以在任何阶段说“grill me”，用内置 `grilling` skill 做交互式压力测试。

### 技术栈

- Python 参考模型；
- cocotb TB，Verilator 为主，Icarus 做兼容性检查；
- SVA 子集，兼顾 Verilator 仿真与 Yosys 形式；
- 覆盖率 = Verilator line/toggle + Python coverpoints；
- 形式 = SymbiYosys/sby，关键控制属性有界证明。

### 回归

| 层级 | 内容 | 预算 |
|---|---|---|
| smoke | 定向 + 10 seeds | < 2 分钟 |
| full | 100+ seeds + 形式 + lint + 综合 | 里程碑/每日 |

失败必须保留 seed、日志、波形、版本；超时按失败处理。

### 签核

证据清单制，不设单一覆盖率百分比作为唯一门槛。硬底线：

- 回归失败 = 0；
- 断言失败 = 0；
- lint error = 0；
- 综合无 latch/多驱/悬空；
- 关键形式属性通过，或降级理由充分。

覆盖率缺口由人决定豁免；豁免必须有理由和 owner。

## 8. 工具链与 rtlctl

- 工具链：固定 release 的 OSS CAD Suite（yosys/sby/verilator/iverilog），Python venv + cocotb；
- 版本写入 `toolchain.lock`；
- `scripts/env.sh` 设置 PATH/PYTHONPATH；
- `rtlctl` 负责状态、manifest 校验、gate、仿真/lint/形式/综合入口和报告。

常用命令：

```bash
source scripts/env.sh
python -m rtlctl toolcheck
python -m rtlctl status SPI_MASTER
python -m rtlctl validate SPI_MASTER
python -m rtlctl review SPI_MASTER G3
python -m rtlctl report SPI_MASTER
```

## 9. 效率度量

以过程指标为主：

- G1/G2/G3 耗时；
- 首次仿真通过率；
- 回归墙钟时间；
- 人工介入次数；
- 评审逃逸缺陷数。

PPA 作为背景记录，不作为流程效率的唯一考核，因为受工艺库和工具版本影响太大。

## 10. 阻塞与升级

触发条件：

- spec 歧义且影响接口/寄存器；
- 工具缺失、版本不兼容、环境损坏；
- 同一失败连续 3 次修复无效；
- 需要改接口、改 must-pass 范围、放宽断言/覆盖；
- 需要联网、装包、访问外部资源。

动作：

1. 写 blocker：现象、最小复现、已尝试、候选原因、需要谁决策；
2. 阶段置 `blocked`；
3. 停止下游，不绕过 gate；
4. 人决策后 `unblock`，记录 resolution；
5. 恢复时从最小复现继续，不重头再来。

## 11. v1 范围

- 全角色框架：13 个 agent（11 专业 + 1 gate-reviewer + 1 orchestrator）；
- 29 个 task skills；
- `rtlctl` 状态机、manifest 校验、gate、工具入口、报告；
- SPI Master 单模块贯通：APB3、单 CS、8-bit、4 模式、16 深 FIFO、中断、内部 loopback；
- HLS/IP/存量优化：契约 + 方法 + 模板，不跑真实工具。

## 12. 怎么开始

1. `source scripts/env.sh`
2. `python -m rtlctl toolcheck` 确认工具；
3. 选择 `rtl-orchestrator` 作为主 agent；
4. 对已有任务运行 `python -m rtlctl status <task>`；
5. 新任务先做 S0，再按 S1 -> G1 -> S2 -> S3 -> G2 -> S4 -> G3 -> S5 -> S6 -> S7 -> S8 推进；
6. 每个 gate 由人审文件并执行 `python -m rtlctl gate <task> <gate> --by <name>`。

## 13. 反模式

- spec 没写完就开始写 RTL；
- 用 RTL 行为反向修改测试；
- 为了让覆盖率好看，删掉难覆盖的 coverpoint；
- 形式证明假设过强，把要证的性质假设掉了；
- agent 直接改别人的文件；
- 卡住时“先往下做，最后一起处理”；
- 签核报告只写“已验证”，不写命令和证据路径。
