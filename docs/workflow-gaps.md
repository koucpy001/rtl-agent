# RTL Agent 工作流复盘

本文档的对象是**工作流**，不是某个 SPI 实现。

- `SPI_MASTER`：greenfield 样板，验证 S0-S8 主链、gate、证据和签核。
- `SPI_MASTER_VLG`：legacy/派生样板，验证 S1-S4 复用、Verilog-2001 端口、同一 TB 的等价性。
- 两个 DUT 的 638/638、24/24 formal、385 FF 只是工作流的证据，不是最终产品。

## 1. 已验证的能力

| 能力 | 证据 |
|---|---|
| 12 个 agent 的职责与单点所有 | 两套任务的阶段产物、manifest hashes |
| 26 个 skills 的阶段方法 | S0-S8 实际执行 |
| `rtlctl` 契约、gate、review、工具入口 | 16 个契约测试、两套 `validate` |
| 人工 gate + 机器审核报告 | G1/G2/G3/ACCEPT 记录、review sha256 |
| 文件即契约、输出哈希、证据路径 | S8 审计 143/143 + VLG 全链 |
| 复用/派生任务 | VLG S1-S4 复用声明、`DUT=sv|vlg` |
| 语言选择 | `doc_language` + 中英文模板 |

## 2. 工作流缺口

| ID | 缺口 | 本轮证据 | 影响 | 建议修复 | 优先级 |
|---|---|---|---|---|---|
| W-01 | 派生任务没有 gate 继承机制 | VLG 为纯复用 S1-S4 仍要重走 G1/G2/G3 | 人工审批负担、形式主义 | `task.yaml` 增加 `inherits`；`rtlctl` 记录 `inherited` gate，ACCEPT 视为已满足 | P0 |
| W-02 | input hash 语义不清，`gates.yaml` 形成自引用 | S8 审计发现输入快照漂移；gate 记录与 stage manifest 互相哈希 | 审计噪声、无法区分真漂移 | 把可变 gate 记录从 hashed `inputs` 移到 `context`；定义 snapshot 语义 | P0 |
| W-03 | 稳定产物与易变运行日志混在 `outputs` | coverage.log/xml 复跑后哈希失配 | 复跑即破坏契约 | 模板/文档区分 `outputs`（稳定）与 `evidence`（易变，仅存在性检查） | P0 |
| W-04 | 证据路径没有生成/校验机制 | vplan 的 `VS-*.log`、`assertions_*.log` 未落盘 | 文档漂移，签核时手工映射 | `rtlctl trace` 生成 F→VF→证据矩阵并检查路径 | P1 |
| W-05 | review report 不是强制项 | G1/G2 在机制引入前没有报告 | 同类 gate 证据不一致 | `rtlctl gate` 默认要求 `--review-report`，例外需显式 flag | P0 |
| W-06 | 批准后的元数据更正靠手工 | G1 拼写修正 + manifest hash 刷新 | 容易破坏 gate 记录 | 增加 `rtlctl amend`，带旧值/新值/原因/时间审计 | P1 |
| W-07 | `doc_language` 未接入 agent/skill 执行 | 语言契约已写，但 agent 仍靠 prompt 自觉 | 新任务可能写错语言 | agent prompt/skill 增加“读取 task.yaml doc_language”；S0 检查 | P1 |
| W-08 | S0 缺少结构化 task brief | SPI S0 只有 task.yaml/manifest | 范围、DoD、复用、语言靠聊天 | 增加 `S0_task_brief.md` 模板和必填检查 | P1 |
| W-09 | TB 复用靠复制 | VLG 复制整套 TB，存在漂移风险 | 多 DUT/多端口任务维护成本高 | 抽出 `flow/lib/tb/` 或参数化 TB 模板，任务引用版本化 harness | P2 |
| W-10 | 工具链探测不够深 | OSS `iverilog` wrapper 自引用，S5 才暴露 | 环境问题晚发现 | `toolcheck --deep`：lint/synth/iverilog/vvp 四个最小 smoke | P2 |
| W-11 | 角色成熟度未标注 | hls-engineer/ip-integrator 只到契约层 | 用户误以为已实战验证 | `docs/roles-raci.md` 增加 maturity 列 | P2 |
| W-12 | 人工 gate 次数没有度量 | VLG 纯复用需要 7 次人工命令 | 无法评估流程负担 | 在 `rtlctl status`/报告中统计 human touches | P2 |

## 3. 工作流验收标准

一套“合理的 RTL agent 工作流”应满足：

1. 新任务一条命令初始化，语言、类型、DoD、复用关系都有记录。
2. 每个 gate 都有独立审核报告；纯复用 gate 不需要重新批准。
3. 批准后不需要手工改哈希；元数据更正有 `rtlctl amend` 审计。
4. 所有证据路径可解析；易变日志不进入 hashed outputs。
5. 第二个结构不同的任务能走完 S0-S8，而不需要改工作流代码。
6. 人工介入点可统计：正常任务 ≤4 个 gate，派生任务 ≤1 个继承确认 + ACCEPT。
7. 工具链在 S0 就能通过最小 smoke，而不是到 S5 才发现 wrapper 问题。

## 4. 建议顺序

1. 完成 VLG S7/S8，作为第二个数据点（不改工作流）。
2. 实现 P0：W-01 gate inheritance、W-02 input semantics、W-03 stable/volatile evidence、W-05 review report mandatory。
3. 用一个新的小任务（例如 FIFO/计数器）验证 P0 后的工作流，不依赖 SPI 的历史上下文。
4. 再决定 P1/P2 是否进入 v0.2。
