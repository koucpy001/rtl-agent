# 工作流 v0.2 设计

v0.1 用 `SPI_MASTER`（greenfield）和 `SPI_MASTER_VLG`（legacy/派生）验证了 S0-S8 主链、gate、证据和签核。v0.2 的目标不是再做一个 RTL 设计，而是修掉 v0.1 暴露的工作流缺陷。

验收对象：**工作流本身**。SPI_MASTER/VLG 只作为回归 fixture。

## 0. 独立性

v0.2 必须是一个**与 SPI_MASTER 无关**的通用 RTL 设计工作流。核心不能依赖任何具体任务、模块名、寄存器名或目录。

| 层 | 内容 | 是否进入发布包 |
|---|---|---|
| Core | `.opencode/agents`、`.opencode/skills`、`docs/`、`rtlctl/`、`flow/templates/`、`scripts/`、`tests/`、`Makefile`、`pyproject.toml`、`AGENTS.md` | 是 |
| Fixtures | `flow/tasks/SPI_MASTER/`、`flow/tasks/SPI_MASTER_VLG/`、`deliver/`、`examples/` | 否 |
| 生成物 | `dist/`、`.venv/`、`tools/`、缓存和波形 | 否 |

规则：

- Core 的代码、模板、agent、skill 不得写死 `SPI_MASTER` 或任何具体任务路径。
- 文档可以把 fixture 当例子，但必须标明“示例不在发布包内”。
- 任务专用脚本放在该任务目录下，不放在全局 `scripts/`。
- `scripts/package_flow.sh` 只打包 core，并检查 `flow/tasks/` 没有泄漏。
- 验收：解包后在空仓库里 `rtlctl init` 一个新任务，能走 S0-S8，不需要 SPI 文件。

## 0.1 完整性

解耦不等于可用。v0.2 的 core 必须自带“下载即可用”的最小闭环：

| 能力 | 交付物 | 验收 |
|---|---|---|
| 安装 | `scripts/setup_python.sh`、`scripts/fetch_oss_cad_suite.sh`、`scripts/env.sh` | `make test` + `toolcheck` |
| 新任务 | `rtlctl init --doc-language`、`S0 task_brief` 模板 | 空目录生成 S0-S8 |
| 设计文档 | 每个 required output 有模板或明确的生成方法 | `flow/templates/README.md` 矩阵齐全 |
| TB/formal | S6/S7/S8 模板 + skills | 新任务能产出证据 |
| 上手 | `docs/quickstart.md` | 不读 SPI 也能走完 |
| 发布 | `scripts/package_flow.sh` | core-only 包，无 fixtures |
| 自检 | `scripts/verify_package.sh` | 解包、测试、init、validate 全过 |
| CI | `.github/workflows/ci.yml` | push/PR 自动跑测试和包自检 |

S5 RTL 和 S6 TB 没有“设计无关”的代码模板；它们由 `rtl-coding`、`rtl-cocotb-tb` skills 生成，模板只提供文档结构和检查单。

### 0.2 P0 实现状态

| 项 | 状态 | 落点 |
|---|---|---|
| W-01 gate inheritance | 已实现 | `task.yaml inherits`、`rtlctl inherit`、`gates.yaml status=inherited`、stale 检查、继承 review |
| W-02 input/context | 已实现 | `manifest.context`、只查存在性；`validate` 仍只哈希 outputs |
| W-03 stable/volatile | 已实现 | 模板注释、`review_policy.strict_evidence`、易变输出校验 |
| W-05 review 必填 | 已实现 | `rtlctl gate` 默认要求 `--review-report`；`--allow-no-review` 记录 exception |

W-04 `rtlctl trace` 与 W-08 S0 task brief 不在本次 P0 范围，留到下一轮；本次验收聚焦“无 SPI 依赖 + AXI-Lite 全流程”。

## 1. 目标

1. 派生/复用任务不再重复走 G1/G2/G3。
2. 批准后不需要手工改哈希。
3. 稳定产物和易变日志有明确边界。
4. 每个 gate 都有审核报告。
5. 新任务一条命令初始化，语言必须由用户先选。
6. 证据路径可自动检查，不靠 S8 手工映射。

## 2. W-01 Gate inheritance

### 数据模型

`task.yaml`：

```yaml
inherits:
  - from: SPI_MASTER
    gates: [G1, G2, G3]
    stages: [S1_spec, S2_arch, S3_microarch, S4_vplan]
```

`gates.yaml`：

```yaml
G1:
  status: inherited
  inherited_from: SPI_MASTER
  source_gate: G1
  source_manifest_sha256: <SPI_MASTER S1 manifest sha256>
  source_review_sha256: <SPI_MASTER G1 review sha256>
  inherited_at: <timestamp>
  note: "Frozen reuse; no VLG-specific content."
```

### 规则

- `inherited` 在 gate 顺序检查中等价于 `approved`。
- `rtlctl review` 对 inherited gate 生成一页继承报告，不再要求人工批准。
- 源任务的 gate 必须已 approved；源 manifest hash 必须与当前文件一致。
- 派生任务若要改接口/寄存器/微架构/must-pass 范围，inheritance 失效，回到对应 gate。
- `rtlctl status` 显示 `inherited`，并给出源 gate。

### 测试

- 派生任务跳过 G1-G3，直接到 S5。
- 源 gate pending 时，inheritance 失败。
- 源 manifest 改动后，inheritance 报告 `STALE`，阻塞 ACCEPT。

## 3. W-02 Input 语义

### 数据模型

```yaml
inputs:        # 不可变输入，记录 sha256，stage 开始时快照
  - path: ../S1_spec/spec.md
    sha256: ...
context:       # 可变记录，只检查存在性
  - path: ../gates.yaml
  - path: ../task.yaml
```

- `gates.yaml`、`task.yaml` 不再进入 hashed `inputs`，消除 gate/manifest 自引用。
- `validate` 只校验 `outputs`；S8 审计对 `inputs` 报漂移，对 `context` 只报缺失。
- 模板和所有阶段 manifest 迁移；旧任务保留原样，`validate` 不强制迁移。

### 测试

- `context` 文件变化不产生 hash 错误。
- `inputs` 文件变化仍报 `STALE`。
- S8 审计分别统计 `inputs` 与 `context`。

## 4. W-03 稳定产物 vs 易变证据

### 规则

| 类别 | 内容 | 校验 |
|---|---|---|
| `outputs` | 源码、配置、确定性报告、manifest | sha256 |
| `evidence` | 运行日志、coverage.dat、波形、tool stdout | 仅存在性 |

- 模板注释明确：`coverage.log`、`smoke.log`、`full.log`、`FP-*.log` 默认进 `evidence`，不进 `outputs`。
- S8 的 `evidence.md` 可以引用 `outputs` 和 `evidence`，但哈希只对 `outputs` 负责。
- 复跑不破坏契约；`validate` 不需要在复跑后手工刷新。

### 测试

- 复跑日志后 `validate` 仍通过。
- 输出文件被改后 `validate` 失败。
- S8 审计区分 stable/volatile。

## 5. W-05 Review 必填

### 规则

- `rtlctl gate` 对 G1/G2/G3/ACCEPT 默认要求 `--review-report`。
- 例外必须显式 `--allow-no-review "<reason>"`，并把 reason 写入 `gates.yaml`。
- `--review-report` 文件必须存在、不能包含 `**FAIL**`，sha256 写入 gate 记录。
- 旧 gate 记录不回填，不重写历史。

### 测试

- 无 review report 的 gate 失败。
- 有 PASS report 的 gate 成功并记录 sha256。
- FAIL report 被拒绝。
- `--allow-no-review` 记录 exception reason。

## 6. W-04 Traceability 命令

`rtlctl trace <task>`：

- 从 `S1_spec/spec.md` 提取 `F-xxx`；
- 从 `S4_vplan/vplan.yaml` 提取 `VF/VS/VC/FP`；
- 从各阶段 manifest `evidence` 和 S8 `evidence.md` 提取路径；
- 生成 `flow/tasks/<task>/traceability.md`；
- 报错条件：F 无 VF、must-pass VF 无证据路径、证据路径不存在。

验收：SPI_MASTER/VLG 的历史证据可映射；新任务必须零缺失。

## 7. W-08 S0 task brief

新增 `S0_intake/task_brief.md`：

- 任务类型与路由；
- 范围/非范围；
- 设计文档语言（用户回答，无默认）；
- 复用关系（`inherits`）；
- 约束与 DoD；
- 第一个阻塞未知。

新任务默认要求；旧任务不强制补写。

## 8. 实施顺序

1. W-05 review 必填（最小工具改动）
2. W-02 input/context 语义
3. W-03 stable/volatile 模板与审计
4. W-01 gate inheritance（最大改动）
5. W-04 trace、W-08 task brief

每一步都先加测试，再改工具/模板/文档；不修改 SPI_MASTER/VLG 的已签核证据。

## 9. v0.2 验收标准

1. 新派生任务：`init` + `inherits` 后，不需要 G1/G2/G3 人工命令即可进入 S5。
2. 复跑 smoke/full/coverage 后，`validate` 不需要手工修哈希。
3. 每个 gate 都有 review report，或有一条显式 exception 记录。
4. `rtlctl trace` 对新任务零缺失；对历史任务给出可解释的映射。
5. 新任务初始化必须询问设计语言，缺少语言直接失败。
6. 一个与 SPI 无关的小任务能走完 S0-S8，不改工作流代码。

## 10. v0.2 P0 验收结果（AXI-LITE_REGFILE）

2026-12-11 完成独立于 SPI 的 AXI4-Lite 寄存器文件全流程验证，ACCEPT 已由人批准。

| Gate | 批准时间 | 结果 |
|---|---|---|
| G1 | 2026-12-11T02:15:47+00:00 | spec/regmap/model 冻结 |
| G2 | 2026-12-11T04:10:47+00:00 | 2-cycle 微架构冻结 |
| G3 | 2026-12-11T09:45:54+00:00 | 57 F、31 VF、45 VS、30 FP 验证计划冻结 |
| ACCEPT | 2026-12-11T15:53:47+00:00 | 签核与交付接受 |

关键证据：

- Full regression：640/640 PASS，0 failed / 0 timeout / 0 skip；
- Formal：30/30 PASS；
- Verilator lint：0 errors / 0 warnings；
- Yosys：`check` 0 problems，199 FF / 346 LUT4（预算 201/340，±20% 内）；
- Functional coverage：153/154；Cross：102/102；
- Code coverage：line 96.43%，toggle 100%；
- `deliver/AXI_LITE_REGFILE/SHA256SUMS`：136 条全部 OK；
- `make test`：27/27 PASS；`scripts/verify_package.sh`：PASS。

ACCEPT 时人明确接受了：

- `VC-029 sync_latency_2_samples` waiver：2FF + 第二级边沿检测下 raw high 到
  status set 最少 3 个 `aclk` 边沿，2-sample bin 在 F-051 下不可达；
- S8 的 `interface_check.log` / `cdc_structure.log` 作为 VF-001/VF-002 的等价
  结构证据；
- 残余风险 R-001..R-010。

已知边界：

- W-04 `rtlctl trace` 与 W-08 S0 task brief 仍按 §0.2 延后；本任务用 S8 手工证据
  索引完成 F/VF 追踪，不声称 `rtlctl trace` 已实现。
- S6 Makefile 的默认 `S6_RESULTS_DIR`/`RESULTS_DIR` 指向 S6 证据目录；复跑必须
  显式重定向（R-007，S7 已记录一次 byte-for-byte 恢复事故）。
- S5/S6/S7 保持 `ready_for_review`，由 ACCEPT 作为覆盖它们的人工 gate（R-009）。
- 无 STA/DFT/硅后、无 burst/multi-outstanding、FP-016/017/029 为 bounded BMC。
