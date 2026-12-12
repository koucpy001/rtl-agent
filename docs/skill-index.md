# Skill 索引

共 29 个 task-level skills。Agent 的 prompt 只保留角色和硬规则；具体方法、检查单和模板在这里。交互式 `grilling` 是 OpenCode 内置 skill，不占 task-level 计数。

| # | Skill ID | 主要使用 Agent | 触发时机 |
|---:|---|---|---|
| 1 | `rtl-task-intake` | rtl-orchestrator | 新任务、任务类型/范围不清 |
| 2 | `rtl-manifest-contract` | 全体 | 每阶段开始/结束、阻塞、交接 |
| 3 | `rtl-gate-review` | rtl-orchestrator、gate-reviewer、signoff-auditor | 阶段 ready_for_review、gate 评审 |
| 4 | `rtl-spec-modeling` | spec-modeler | S1 规格建模 |
| 5 | `rtl-register-map` | spec-modeler、rtl-designer | 寄存器接口设计 |
| 6 | `rtl-behavioral-model` | spec-modeler、tb-engineer | 参考模型、scoreboard oracle |
| 7 | `rtl-architecture-exploration` | arch-explorer | S2 方案对比 |
| 8 | `rtl-performance-modeling` | arch-explorer | 吞吐/延迟/缓冲量化 |
| 9 | `rtl-microarchitecture` | microarchitect | S3 微架构 |
| 10 | `rtl-fsm-design` | microarchitect、rtl-designer | FSM 设计/实现 |
| 11 | `rtl-timing-budget` | microarchitect | 时序预算、流水线切分 |
| 12 | `rtl-clock-reset` | microarchitect、rtl-designer | 多时钟、复位、CDC |
| 13 | `rtl-verification-planning` | verif-planner | S4 验证计划 |
| 14 | `rtl-coverage-modeling` | verif-planner、tb-engineer | 覆盖点、闭合、豁免 |
| 15 | `rtl-formal-planning` | verif-planner、tb-engineer | 形式目标、sby 配置 |
| 16 | `rtl-coding` | rtl-designer | S5 RTL 编码 |
| 17 | `rtl-lint-synth` | rtl-designer、signoff-auditor | lint、综合检查 |
| 18 | `rtl-cocotb-tb` | tb-engineer | S6 TB 实现 |
| 19 | `rtl-scoreboard` | tb-engineer | 自检测、事务比对 |
| 20 | `rtl-sva` | tb-engineer | 断言、协议不变量 |
| 21 | `rtl-regression` | tb-engineer、debug-engineer | smoke/full 回归 |
| 22 | `rtl-debug-triage` | debug-engineer | 失败分类、根因、patch |
| 23 | `rtl-legacy-optimization` | debug-engineer | 存量 RTL 优化 |
| 24 | `rtl-hls` | hls-engineer | HLS 路径 |
| 25 | `rtl-ip-reuse` | ip-integrator | IP 复用 |
| 26 | `rtl-signoff-report` | signoff-auditor | S8 签核报告 |
| 27 | `rtl-design-grilling` | spec-modeler、arch-explorer、microarchitect、verif-planner | S1-S4 设计决策拷问；gate 前写 `grill.md` |
| 28 | `rtl-design-interview` | design-interviewer | S0 用户意图访谈；使用 `grilling` + `rtl-design-grilling`，写 `S0_intake/interview.md` |
| 29 | `rtl-model-assignment` | rtl-orchestrator、全体 | 首次使用/重分配模型；列出 `opencode models`，推荐并写入本地 `agents.<id>.model` |

## 加载方式

在 OpenCode 中，skill 通过 `skill` 工具按 ID 加载。Agent 的 prompt 里点名需要的 skill；模型会根据 `description` 自动发现相关 skill。

## 维护约定

- 一个 skill 只解决一类任务；超过约 150 行就考虑拆。
- `description` 必须写清楚“做什么 + 什么时候用”，否则模型不会选中。
- 新增/删除 skill 时同步更新本索引和对应 agent 的 prompt。
- Skill 中的命令和路径必须可执行；不能只写概念。
