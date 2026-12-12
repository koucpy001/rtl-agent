# rtl-agent

面向数字前端 RTL 设计与验证的 agent 工作流：**阶段化流程 + 文件契约 + 人工 gate + `rtlctl` 硬校验**。

## 这是什么

拿到一个 RTL 任务后，按 S0-S8 推进：

```text
S0 受理 -> S1 规格 -> G1 -> S2 架构 -> S3 微架构 -> G2
        -> S4 验证计划 -> G3 -> S5 RTL -> S6 TB -> S7 调试 -> S8 签核 -> ACCEPT
```

- 11 个专业 subagent + 1 个 gate-reviewer + 1 个 orchestrator；
- 29 个 task-level skills；
- `rtlctl` 管理 manifest、gate、报告和 EDA 工具入口；
- v1 样板：SPI Master（APB3、单 CS、8-bit、4 模式、16 深 FIFO、中断、loopback）。
- v0.2 独立验证：AXI-Lite 寄存器文件（8 寄存器、W1C 中断、固定 2-cycle 响应）。

## 当前状态

| 项 | 状态 |
|---|---|
| 流程/契约/模板 | 已建立 |
| Agent 定义（13 个） | 已建立 |
| Skills（29 个） | 已建立 |
| `rtlctl` + 单元测试 | 已建立，40 个契约测试通过 |
| 设计文档语言 | S0 必填，用户选择 `zh-CN` 或 `en`，无默认 |
| 设计访谈 | S0 默认启用 `interview.md`；`design-interviewer` 用 grill-me 技能向用户确认意图 |
| 设计拷问 | S1-S4 默认启用 `grill.md`，gate review 检查 |
| v0.3 设计访谈 | `design-interviewer` + `rtl-design-interview`；G1/G2/G3 检查 resolved/waived |
| v0.4 模型分配 | `rtlctl models` 列出/推荐；DS 4.1 Flash 为工作马，关键阶段推荐 Qwen4 Max；默认最强推理档位，用户逐 agent 确认后写本地 `.opencode` |
| v0.2 P0 验收 | **已完成**：AXI-Lite 全流程 ACCEPT approved（2026-12-11） |
| AXI_LITE_REGFILE | 640/640 tests、30/30 formal、coverage 153/154 + 102/102、ACCEPT approved |
| OSS CAD Suite | 已安装并校验（Verilator 5.055 / Icarus 14.0 / Yosys 0.71 / SBY 0.71） |

## 核心与验证样本

- **核心**：`.opencode/agents`、`.opencode/skills`、`docs/`、`rtlctl/`、`flow/templates/`、`scripts/`、`tests/`、`Makefile`、`pyproject.toml`。
- **验证样本（fixtures）**：`flow/tasks/SPI_MASTER/`（greenfield，ACCEPT approved）、`flow/tasks/SPI_MASTER_VLG/`（Verilog-2001 派生，ACCEPT approved）、`flow/tasks/AXI_LITE_REGFILE/`（v0.2 独立验证，固定 2-cycle，ACCEPT approved）、`deliver/`。
- 核心不依赖任何 fixture；`scripts/package_flow.sh` 只打包核心，不包含 `flow/tasks/`。
- 用核心设计新 RTL 项目时，从 `rtlctl init <TASK> --doc-language zh-CN|en` 开始，不需要 SPI 文件。

## 快速开始

```bash
source scripts/env.sh
python -m rtlctl toolcheck
python -m rtlctl status SPI_MASTER
python -m rtlctl validate SPI_MASTER
python -m rtlctl review SPI_MASTER ACCEPT
python -m rtlctl report SPI_MASTER

# v0.2 独立验证样本
python -m rtlctl status AXI_LITE_REGFILE
python -m rtlctl validate AXI_LITE_REGFILE
```

或使用 Makefile：

```bash
make test
make validate TASK=SPI_MASTER
make status TASK=SPI_MASTER
make report TASK=SPI_MASTER
```

新任务：

```bash
python -m rtlctl init MY_BLOCK --type greenfield --title "My block" \
  --brief "..." --doc-language zh-CN
```

完整上手见 `docs/quickstart.md`；下载可用性用 `scripts/verify_package.sh` 验证。
`SPI_MASTER` 是仓库里的验证样本，不是工作流依赖。

## 目录

```text
.opencode/
  agents/            13 个 agent 定义
  skills/            29 个 task-level skills
docs/
  methodology.md     方法论主文档
  roles-raci.md      RACI 与权限矩阵
  skill-index.md     skill -> agent 映射
  decisions.md       ADR 决策记录
flow/
  templates/         manifest/spec/regmap/microarch/vplan/signoff 模板
  tasks/SPI_MASTER/  样板任务（v1）
  tasks/AXI_LITE_REGFILE/  v0.2 独立验证任务
rtlctl/              状态机、manifest 校验、gate、工具入口、报告
tests/               rtlctl 契约测试
scripts/             env、工具链下载、Python 环境
deliver/             签核后的交付视图
```

## Agent 与权责

| Agent | 职责 |
|---|---|
| `rtl-orchestrator` | S0、路由、gate 顺序；不写设计文件、不批 gate |
| `design-interviewer` | S0 用户意图访谈；用 `grilling`/`rtl-design-interview` 提问并写 `interview.md` |
| `spec-modeler` | S1 规格、寄存器映射、行为模型 |
| `arch-explorer` | S2 方案探索与性能预算 |
| `microarchitect` | S3 微架构、FSM、时序、编码计划 |
| `verif-planner` | S4 验证计划、覆盖、形式目标 |
| `rtl-designer` | S5 手写 RTL |
| `hls-engineer` | S5 旁路，HLS 契约（v1 不跑工具） |
| `ip-integrator` | S5 旁路，IP 复用契约（v1 不跑工具） |
| `tb-engineer` | S6 cocotb TB、scoreboard、断言 |
| `debug-engineer` | S7 失败分类、根因、patch、存量优化 |
| `signoff-auditor` | S8 证据审计、签核报告、交付视图 |
| `gate-reviewer` | 每次 gate 前独立审核，生成 `reviews/<GATE>-review.md`；不批 gate |

严格单点所有：每个文件只有一个写者；调试角色只产出 patch。详见 `docs/roles-raci.md`。

## Gate

| Gate | 阶段 | 批准人 |
|---|---|---|
| G1 | S1 规格 | 人 |
| G2 | S3 微架构 | 人 |
| G3 | S4 验证计划 | 人 |
| ACCEPT | S8 签核 | 人 |

Agent 只能把阶段置为 `ready_for_review`；每次 gate 前由 `gate-reviewer` 生成审核报告，人在批准时附上：

```bash
python -m rtlctl review SPI_MASTER G1
python -m rtlctl gate SPI_MASTER G1 --by "Your Name" \
  --review-report reviews/G1-review.md
```

人工批准也可以使用 human-only helper（不要加入 agent shell 白名单）：

```bash
scripts/approve_gate.sh SPI_MASTER G3 "G3 reviewer" \
  "SPI_MASTER-G3-20261209-01: verification plan accepted" \
  reviews/G3-review.md
```

`rtlctl gate` 不在任何 agent 的 shell 白名单中；`FAIL` 报告不能进入 gate。`--review-report` 默认必填，例外必须用 `--allow-no-review "<reason>"` 记录原因。

派生任务复用已批准阶段：

```yaml
# task.yaml
inherits:
  - from: SOURCE_TASK
    gates: [G1, G2, G3]
    stages: [S1_spec, S2_arch, S3_microarch, S4_vplan]
```

```bash
python -m rtlctl inherit MY_TASK
```

只有 G1/G2/G3 可继承；ACCEPT 始终人工批准；源 manifest/review 变化会使继承 STALE。

## 工具链

固定版本 OSS CAD Suite（yosys/sby/verilator/iverilog），版本与 sha256 见 `toolchain.lock`。

```bash
scripts/fetch_oss_cad_suite.sh   # 下载、校验、解压
scripts/setup_python.sh          # .venv + cocotb/pytest/PyYAML
source scripts/env.sh
python -m rtlctl toolcheck
```

## 文档

- 方法论：`docs/methodology.md`
- RACI/权限：`docs/roles-raci.md`
- Skill 索引：`docs/skill-index.md`
- 决策记录：`docs/decisions.md`
- 流程目录约定：`flow/README.md`
