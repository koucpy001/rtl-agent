# rtl-agent 项目规则

本文件是项目级 instruction，所有在本目录工作的 agent 都必须遵守。全局 `~/.config/opencode/AGENTS.md` 仍然有效；冲突时以更严格的规则为准。

## 先读

1. `docs/methodology.md` — 流程、gate、验证策略。
2. `docs/roles-raci.md` — 产物所有权与权限。
3. `flow/README.md` — 阶段目录与 manifest 约定。
4. 当前任务的 `task.yaml` 和阶段 `manifest.yaml`。

## 硬规则

- **不要执行 `rtlctl gate`。** G1/G2/G3/ACCEPT 只能由人批准；agent 只能把阶段置为 `ready_for_review`。
- **每次 gate 前先出审核报告。** 运行 `python -m rtlctl review <TASK> <GATE>` 或由 `gate-reviewer` 生成 `reviews/<GATE>-review.md`；`FAIL` 报告禁止进入 gate；人工批准时附上 `--review-report`。
- **严格单点所有。** 只写自己阶段目录；跨域修改写 patch 或提案，由 owner 应用。
- **文件即契约。** 阶段交接以 manifest 和固定产物为准，聊天记录不算。
- **不要绕过阻塞。** 遇到 spec 歧义、工具失败、连续 3 次修复失败，写 blocker 并停。
- **不要改测试/断言/覆盖目标来让结果变绿。** 放松标准需要人批准并记录理由。
- **接口/寄存器变更回到 G1。** 微架构边界变更回到 G2；must-pass 范围变更回到 G3。
- **工具链变更由人执行。** 不自行联网、装包或修改 `toolchain.lock`。

## 语言

- Subagent、skills、模板、CLI 等工作流文档：English，固定不随项目变化。
- RTL 设计产物（S0-S8 的 spec/architecture/microarch/vplan/signoff/evidence/README）：语言必须在 S0 先询问用户，写入 `task.yaml` 的 `doc_language.design`（`zh-CN` 或 `en`，**无默认值**）；`rtlctl init` 缺少 `--doc-language` 会直接报错。
- 代码、标识符、注释、commit message、日志、工具输出：English；YAML 键、稳定 ID、信号/寄存器名保持 English。
- 业务语义、验收标准、面向用户的结论：跟随 `doc_language.user_facing`（默认与 design 一致）。
- Gate 审核报告：English（`doc_language.review: en`）；面向人的结论摘要可以用中文。
- 旧任务（`task.yaml` 没有 `doc_language`）：沿用既有英文产物，不重写已签核证据。
- 技术术语保持英文，不翻译。

## 常用命令

```bash
source scripts/env.sh
python -m rtlctl status <TASK>
python -m rtlctl validate <TASK>
python -m rtlctl stage <TASK> <STAGE> --set ready_for_review
python -m rtlctl report <TASK>
```

## 交付

- S8 产物：`S8_signoff/signoff.md`、`evidence.md`、`tool_report.md`。
- 交付视图：`deliver/<TASK>/`。
- 签核报告必须写清：做了什么、证据路径、未覆盖项、残余风险。
