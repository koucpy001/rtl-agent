# Flow 目录约定

## 任务

每个任务一个目录：`flow/tasks/<TASK_ID>/`。任务 ID 使用大写 snake case，例如 `SPI_MASTER`。

## 阶段

固定 S0-S8，每个阶段一个目录和一个 `manifest.yaml`：

```text
S0_intake/     task.yaml, manifest.yaml, task_brief.md, interview.md
S1_spec/       spec.md, regmap.yaml, model.py, open_questions.md
S2_arch/       architecture.md, decision.md, perf_model.py (optional)
S3_microarch/  microarch.md, fsm.md, timing.md, coding_plan.md
S4_vplan/      vplan.yaml, coverage.yaml, formal.yaml, signoff.yaml
S5_rtl/        rtl/core/**, hls/**, ip/**, manifest.yaml
S6_tb/         tb/**, sim/Makefile, formal/*.sby, manifest.yaml
S7_debug/      triage.md, failures.yaml, patches/**, manifest.yaml
S8_signoff/    signoff.md, evidence.md, tool_report.md, manifest.yaml
reviews/       G1-review.md, G2-review.md, G3-review.md, ACCEPT-review.md
```

`manifest.yaml` 是机器校验的契约；`gates.yaml` 记录人工批准，只能由 `rtlctl gate` 写入。`reviews/` 是 gate-reviewer 的审核报告，不是批准。

## 状态流转

```text
draft -> in_progress -> ready_for_review -> approved
                         |
                         +-> blocked -> in_progress
```

- 有 gate 的阶段，`approved` 只能由人通过 `rtlctl gate` 设置；
- S0 没有 gate，orchestrator 可以在 `task.yaml` 完整后置为 `approved`；
- `blocked` 必须带 blocker，写清现象、已尝试、候选原因、需要谁决策。

## 文件所有权

| 目录 | Owner |
|---|---|
| `S0_intake/`、`task.yaml` | rtl-orchestrator |
| `S0_intake/interview.md` | design-interviewer |
| `S1_spec/` | spec-modeler |
| `S2_arch/` | arch-explorer |
| `S3_microarch/` | microarchitect |
| `S4_vplan/` | verif-planner |
| `S5_rtl/rtl/core/` | rtl-designer |
| `S5_rtl/hls/`、`rtl/hls_gen/` | hls-engineer |
| `S5_rtl/ip/`、`rtl/ip_wrap/` | ip-integrator |
| `S6_tb/` | tb-engineer |
| `S7_debug/` | debug-engineer |
| `S8_signoff/`、`deliver/` | signoff-auditor |

跨域修改：写 patch/提案，由 owner 应用；接口/寄存器变更回到 G1。

## 命令

```bash
python -m rtlctl status <TASK>
python -m rtlctl validate <TASK>
python -m rtlctl stage <TASK> <STAGE> --set ready_for_review
python -m rtlctl block <TASK> <STAGE> --reason "..." --owner <AGENT>
python -m rtlctl unblock <TASK> <STAGE> --resolution "..."
python -m rtlctl review <TASK> <GATE>
python -m rtlctl inherit <TASK>
python -m rtlctl report <TASK>
python -m rtlctl models --status
python -m rtlctl models --recommend
```

人工 gate 批准时带上审核报告：

```bash
python -m rtlctl gate <TASK> <GATE> --by "<reviewer>" \
  --review-report reviews/<GATE>-review.md
```

`--review-report` 是默认必填；只有显式 `--allow-no-review "<reason>"` 才能例外，原因写入 `gates.yaml`。

派生任务先在 `task.yaml` 声明 `inherits`，再由 orchestrator 运行 `rtlctl inherit`：

```bash
python -m rtlctl inherit <TASK>
python -m rtlctl status <TASK>   # G1=inherited(SOURCE_TASK)
```

只有 G1/G2/G3 可以继承；ACCEPT 始终人工批准。源 manifest/review 变化后 `validate` 会报 STALE。

## 模板

`flow/templates/` 下是人工/agent 起草时用的模板。`rtlctl init` 会生成阶段目录、空 manifest 和 `gates.yaml`；模板不会自动填内容。
