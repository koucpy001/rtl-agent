# 快速开始：把工作流用于一个新的 RTL 项目

本文面向“下载后直接用”的用户。工作流核心不依赖 `SPI_MASTER`；SPI 只是仓库里的验证样本。

## 1. 需要什么

- 一个支持 subagent + skills 的 agent harness（当前实现是 OpenCode）；
- Python 3.10+、`PyYAML`、`make`；
- OSS CAD Suite（Verilator / Icarus / Yosys / SBY）；
- 建议 4 核 / 3 GB 以上；形式验证一次只跑一个。

工作流文档（agent、skills、模板、gate 报告）使用 English；RTL 设计产物语言由用户在 S0 选择。

## 2. 安装

```bash
# 下载或 clone 后，在仓库根目录
scripts/setup_python.sh          # 创建 .venv，安装 PyYAML 等
scripts/fetch_oss_cad_suite.sh   # 下载并校验 OSS CAD Suite
source scripts/env.sh
make test                        # 38 个契约测试
python -m rtlctl toolcheck       # 确认 verilator/iverilog/yosys/sby
```

首次使用 OpenCode 时，`rtl-orchestrator` 会自动检查
`python3 -m rtlctl models --status`。如果是 `unassigned`，它会加载
`rtl-model-assignment` skill，列出 `opencode models`、给出每个 subagent 的推荐，
由你确认、修改或跳过。分配写入本地 `.opencode/opencode.json` 和
`.opencode/model-assignments.json`，两者都 gitignore；不会提交到仓库。

## 3. 新建任务

```bash
python -m rtlctl init MY_BLOCK --type greenfield \
  --title "我的模块" --brief "一句话说明功能和用途" \
  --doc-language zh-CN
```

- `--doc-language` **必填**，可选 `zh-CN` 或 `en`；没有默认值。
- 先问用户设计文档用哪种语言，再执行 init。
- 新任务会生成 `doc_language`、`review_policy.design_grilling: true`、
  `review_policy.design_interview: true` 和 S0-S8 目录。
- 中文项目用 `flow/templates/`，英文项目用 `flow/templates/en/`。

## 4. 用 agent 推进

在 OpenCode 中选择 `rtl-orchestrator`，由它按阶段派发：

| 阶段 | Owner | 主要产物 | Gate |
|---|---|---|---|
| S0 | rtl-orchestrator + design-interviewer | `task.yaml`、`task_brief.md`、`interview.md` | 无 |
| S1 | spec-modeler | `spec.md`、`regmap.yaml`、`model.py`、`open_questions.md`、`grill.md` | G1 |
| S2 | arch-explorer | `architecture.md`、`decision.md`、`perf_model.py`、`grill.md` | 无 |
| S3 | microarchitect | `microarch.md`、`fsm.md`、`timing.md`、`coding_plan.md`、`grill.md` | G2 |
| S4 | verif-planner | `vplan.yaml`、`coverage.yaml`、`formal.yaml`、`signoff.yaml`、`grill.md` | G3 |
| S5 | rtl-designer | `rtl/core/` | 无 |
| S6 | tb-engineer | `tb/`、sim/formal 证据 | 无 |
| S7 | debug-engineer | `triage.md`、`failures.yaml`、`patches/` | 无 |
| S8 | signoff-auditor | `signoff.md`、`evidence.md`、`tool_report.md`、`deliver/` | ACCEPT |

每一步都以 `manifest.yaml` + 输出哈希交接；不要用聊天记录代替文件。

S0 在 task brief 和设计语言确认后，orchestrator 会启动 `design-interviewer`。
它用 `grilling` + `rtl-design-interview` 一次问一个问题，把回答写入
`S0_intake/interview.md`；每行都要有 Decision。`open` 行必须进入 S0 manifest
的 `open_questions`，`waived` 行必须有人和理由。G1/G2/G3 review 会检查访谈记录
已 resolved/waived。

## 5. Gate

Agent 只能把阶段置为 `ready_for_review`。每次 gate 前先生成审核报告：

```bash
python -m rtlctl review MY_BLOCK G1
# 查看 reviews/G1-review.md；FAIL 不能进 gate
```

由人批准：

```bash
python -m rtlctl gate MY_BLOCK G1 --by "<reviewer>" \
  --review-report reviews/G1-review.md
```

顺序：G1 → G2 → G3 → ACCEPT。`rtlctl gate` 不在任何 agent 的 shell 白名单中。

`rtlctl gate` 默认要求 `--review-report`；只有显式 `--allow-no-review "<reason>"` 才能例外，原因会写入 `gates.yaml`。新任务的 `review_policy.strict_evidence: true` 会阻止把 `.log/.vcd/.fst/.xml` 放进 `outputs`。

派生任务复用已批准的上游阶段：

```yaml
# task.yaml
inherits:
  - from: SOURCE_TASK
    gates: [G1, G2, G3]
    stages: [S1_spec, S2_arch, S3_microarch, S4_vplan]
```

```bash
python -m rtlctl inherit MY_BLOCK
python -m rtlctl status MY_BLOCK   # G1=inherited(SOURCE_TASK)
```

继承只适用于 G1/G2/G3；ACCEPT 必须人工批准。源 manifest/review 变化后继承会变 STALE，`validate` 直接报错。

`manifest.yaml` 里 `inputs` 是不可变输入（有 sha256），`context` 是可变记录（只查存在性，例如 `../gates.yaml`），`outputs` 是稳定产物，运行日志放 `evidence`。复跑 smoke/full/coverage 后不需要手工刷新输出哈希。

## 6. 设计拷问

S1-S4 默认要求 `grill.md`（`review_policy.design_grilling: true`）。在 `ready_for_review` 前：

- 按 `rtl-design-grilling` 的阶段问题清单拷问设计；
- 每个未决项同时写入 `open_questions`；
- gate review 会检查 `grill.md` 是否存在。

人工也可以随时说“grill me”，使用内置 `grilling` 做交互式压力测试。

## 7. 验证“下载可用”

```bash
scripts/verify_package.sh
```

它会：打包 core → 解包到临时目录 → 跑测试 → `rtlctl init` 一个全新任务 → `validate`，并确认包内没有 `flow/tasks/` fixture。

只打包 core：

```bash
scripts/package_flow.sh dist v0.2.0
```

## 8. 常见问题

| 现象 | 处理 |
|---|---|
| `doc_language is required` | 先问用户语言，再传 `--doc-language` |
| `validate` 报 hash mismatch | 检查是否把运行日志放进了 `outputs`；日志应放 `evidence` |
| `rtlctl gate` 被拒 | 检查前一个 gate 是否 approved、review 是否 FAIL、是否有 blocker |
| `iverilog` 失败 | 确认使用 `SIM=icarus ICARUS_BIN_DIR=/usr/bin EXTRA_ARGS=`；OSS `vvp` wrapper 会污染 `PYTHONHOME` |
| agent 写错目录 | 检查 `docs/roles-raci.md`；跨域修改必须走 patch |

## 9. 结束条件

- S8 `ready_for_review` 且 `reviews/ACCEPT-review.md` = PASS；
- 人执行 ACCEPT；
- `deliver/<TASK>/` 自包含，`SHA256SUMS` 校验通过。
