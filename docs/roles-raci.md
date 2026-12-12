# Agent RACI 与权限矩阵

## 1. 产物 RACI

R = 负责产出；A = 最终批准；C = 需要评审；I = 知会。

| 产物 | R | A | C | I |
|---|---|---|---|---|
| `task.yaml` | rtl-orchestrator | 人（S0 确认） | spec-modeler | 全体 |
| `S0_intake/interview.md` | design-interviewer | 人（回答/豁免） | rtl-orchestrator、spec-modeler | 全体 |
| `S1_spec/spec.md` | spec-modeler | 人（G1） | arch-explorer、verif-planner | rtl-designer |
| `S1_spec/regmap.yaml` | spec-modeler | 人（G1） | microarchitect、tb-engineer | rtl-designer |
| `S1_spec/model.py` | spec-modeler | 人（G1） | tb-engineer | verif-planner |
| `S1_spec/open_questions.md` | spec-modeler | 人（G1） | orchestrator | 全体 |
| `S2_arch/architecture.md` | arch-explorer | orchestrator | microarchitect、verif-planner | 人 |
| `S2_arch/decision.md` | arch-explorer | orchestrator | microarchitect | 人 |
| `S3_microarch/microarch.md` | microarchitect | 人（G2） | rtl-designer、verif-planner | tb-engineer |
| `S3_microarch/fsm.md` | microarchitect | 人（G2） | rtl-designer | tb-engineer |
| `S3_microarch/timing.md` | microarchitect | 人（G2） | rtl-designer | signoff-auditor |
| `S3_microarch/coding_plan.md` | microarchitect | 人（G2） | rtl-designer | orchestrator |
| `S4_vplan/vplan.yaml` | verif-planner | 人（G3） | tb-engineer、rtl-designer | signoff-auditor |
| `S4_vplan/coverage.yaml` | verif-planner | 人（G3） | tb-engineer | signoff-auditor |
| `S4_vplan/formal.yaml` | verif-planner | 人（G3） | tb-engineer | signoff-auditor |
| `S4_vplan/signoff.yaml` | verif-planner | 人（G3） | signoff-auditor | 人 |
| `S5_rtl/rtl/core/**` | rtl-designer | orchestrator | microarchitect | verif-planner |
| `S5_rtl/hls/**` | hls-engineer | orchestrator | rtl-designer | 人 |
| `S5_rtl/ip/**` | ip-integrator | orchestrator | rtl-designer | 人 |
| `S6_tb/tb/**` | tb-engineer | orchestrator | verif-planner | rtl-designer |
| `S6_tb/sim/**` | tb-engineer | orchestrator | verif-planner | debug-engineer |
| `S6_tb/formal/**` | tb-engineer | orchestrator | verif-planner | signoff-auditor |
| `S7_debug/triage.md` | debug-engineer | orchestrator | rtl-designer 或 tb-engineer | 人 |
| `S7_debug/failures.yaml` | debug-engineer | orchestrator | 相关 owner | signoff-auditor |
| `S7_debug/patches/**` | debug-engineer | orchestrator | 相关 owner | 人 |
| `S8_signoff/signoff.md` | signoff-auditor | 人（ACCEPT） | 全体 | 人 |
| `S8_signoff/evidence.md` | signoff-auditor | 人（ACCEPT） | verif-planner | 人 |
| `deliver/<TASK>/**` | signoff-auditor | 人（ACCEPT） | 全体 | 人 |
| `gates.yaml` | rtlctl + 人 | 人 | signoff-auditor | 全体 |
| `reviews/<GATE>-review.md` | gate-reviewer | 人（gate） | orchestrator | stage owner |

## 2. 权限矩阵

| Agent | 读 | 写 | 子 agent | 网络 | gate |
|---|---|---|---|---|---|
| rtl-orchestrator | 全工程 | `S0_intake/`、`task.yaml` | 可发起全部专业 agent | 禁止 | 禁止 |
| design-interviewer | 全工程 | `S0_intake/interview.md` | 禁止 | 禁止 | 禁止 |
| spec-modeler | 全工程 | `S1_spec/` | 禁止 | 禁止 | 禁止 |
| arch-explorer | 全工程 | `S2_arch/` | 禁止 | 禁止 | 禁止 |
| microarchitect | 全工程 | `S3_microarch/` | 禁止 | 禁止 | 禁止 |
| verif-planner | 全工程 | `S4_vplan/` | 禁止 | 禁止 | 禁止 |
| rtl-designer | 全工程 | `S5_rtl/rtl/core/`、`S5_rtl/manifest.yaml` | 禁止 | 禁止 | 禁止 |
| hls-engineer | 全工程 | `S5_rtl/hls/`、`rtl/hls_gen/` | 禁止 | 禁止 | 禁止 |
| ip-integrator | 全工程 | `S5_rtl/ip/`、`rtl/ip_wrap/` | 禁止 | 禁止 | 禁止 |
| tb-engineer | 全工程 | `S6_tb/` | 禁止 | 禁止 | 禁止 |
| debug-engineer | 全工程 | `S7_debug/` | 禁止 | 禁止 | 禁止 |
| signoff-auditor | 全工程 | `S8_signoff/`、`deliver/` | 禁止 | 禁止 | 禁止 |
| gate-reviewer | 全工程 | `reviews/` | 禁止 | 禁止 | 禁止 |

## 3. 变更权限

| 变更 | 允许的人/agent | 额外要求 |
|---|---|---|
| 改接口/寄存器 | spec-modeler | 回到 G1 人审 |
| 改微架构模块边界 | microarchitect | 回到 G2 人审 |
| 改 must-pass 范围 | verif-planner | 回到 G3 人审 |
| 改 RTL 行为 | rtl-designer | 需有 spec/vplan 依据 |
| 改 TB 期望 | tb-engineer | 需有 spec/model 依据；不能因 RTL 红了就改期望 |
| 改断言/覆盖目标 | tb-engineer + verif-planner | 需记录理由；放松目标要人批 |
| 应用 debug patch | 对应 owner | debug-engineer 只产出 diff |
| 批 gate | 人 | 执行 `rtlctl gate` |
| 改 subagent 模型 | rtl-orchestrator + 人 | 使用 `rtlctl models`；用户确认；写本地 gitignored 配置 |
| 改方法论/权限 | 人 | 更新 docs 与 opencode.json |

## 4. 升级矩阵

| 情况 | 升级给 | 动作 |
|---|---|---|
| spec 歧义影响接口 | 人 | S1 blocked，列候选方案 |
| 微架构与 spec 冲突 | 人 | S3 blocked，回 G1 或 G2 |
| 连续 3 次修复失败 | 人 | S7 blocked，附最小复现 |
| 工具缺失/版本不兼容 | 人 | 环境 blocker，不自行装包 |
| 需要放宽断言/覆盖 | 人 | 记录理由和影响 |
| 需要改 gate 标准 | 人 | 重新评审方法论 |

## 5. 签核权

- 验证证据由 signoff-auditor 汇总；
- ACCEPT 由人批准；
- RTL designer 不能给自己的 RTL 签核；
- TB engineer 不能单方面宣布覆盖闭合；
- orchestrator 不能代替人批 gate。

## 6. 审核报告

- 每次 gate 前由 `gate-reviewer` 生成 `flow/tasks/<TASK>/reviews/<GATE>-review.md`；
- 报告包含确定性检查、开放问题/waiver、证据路径、残余风险和 `PASS/FAIL` 建议；
- 报告是**证据**，不是批准；`FAIL` 报告禁止进入 gate；
- 人批准 gate 时通过 `--review-report reviews/<GATE>-review.md` 把报告路径和哈希写入 `gates.yaml`；
- gate-reviewer 不写 RTL/TB/spec，不修改 waiver，不运行 `rtlctl gate`。
