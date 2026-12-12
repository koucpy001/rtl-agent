# RTL 设计访谈：TASK_ID

> 由 `design-interviewer` 在 S0 填写；一个用户回答对应一行。
> 表头保持 English，问题/回答/决策跟随 `doc_language.design`。
> `Status` 只允许 `resolved` 或 `waived`；未决项用 `open` 并同步到 S0 manifest
> 的 `open_questions`。`waived` 必须写清 human owner 和豁免理由。

| Field | Value |
|---|---|
| Task | `TASK_ID` |
| Stage | `S0_intake` |
| Interviewer | `design-interviewer` |
| Design language | `zh-CN` |
| Last updated | `YYYY-MM-DDTHH:MM:SS+00:00` |

## 访谈记录

| ID | Question | Answer | Decision | Status | Owner | Affects |
|---|---|---|---|---|---|---|
| DI-001 | 这个模块最重要的用户场景是什么？ |  |  | open | user | S1/F-xxx |
| DI-002 | 哪个行为是绝对不能发生的？ |  |  | open | user | S1/F-xxx |
| DI-003 | 接口、寄存器或复位语义中，哪个假设最可能错？ |  |  | open | user | S1/S3 |
| DI-004 | 错误、边界或并发场景中，哪个必须优先覆盖？ |  |  | open | user | S4 |
| DI-005 | 什么证据能让你确认设计方向符合预期？ |  |  | open | user | G1/G3 |

## 未决项

- 如果存在 `open` 行，在这里列出它影响的需求/阶段和需要谁回答；同时写入
  `S0_intake/manifest.yaml` 的 `open_questions`。

## 复核点

- G1：访谈记录已 resolved/waived，S1 需求与决策一致。
- G2：微架构没有偏离用户在 S0 确认的方向；如需变更，补访谈行。
- G3：must-pass 范围和证据期望仍符合用户确认的验收标准。
