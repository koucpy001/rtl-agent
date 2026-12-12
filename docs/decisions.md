# 决策记录（ADR）

记录本工程的关键取舍。后续修改流程、权限或工具链时，先在这里追加一条，不要只改 prompt。

## D-001 三阶段人工 gate

- **决策**：G1 规格、G2 微架构、G3 验证计划由人批准；其余执行自动化。
- **理由**：RTL 错误的代价极不对称，架构/规格错误会让后续编码和验证全部返工。
- **后果**：agent 只能置 `ready_for_review`；`approved` 只能由人执行 `rtlctl gate`。

## D-002 文件即契约

- **决策**：阶段之间只通过固定目录和 `manifest.yaml` 交接。
- **理由**：对话上下文会漂移，无法审计和回滚。
- **后果**：每个阶段必须有 manifest；聊天记录不作为验收依据。

## D-003 九阶段主链

- **决策**：S0 受理、S1 规格、S2 架构、S3 微架构、S4 验证计划、S5 RTL、S6 TB、S7 调试、S8 签核。
- **理由**：把“做成什么样”和“行为是什么”分开，避免 spec 与 RTL 对不上。
- **后果**：交接次数增加，manifest 必须机器可校验。

## D-004 严格单点所有

- **决策**：每个文件只有一个写者；调试角色只产出 patch。
- **理由**：共享写权限会让 spec、RTL、TB 互相“将就”，最终无法判断真相。
- **后果**：跨域修改需要 owner 应用 patch，速度略慢但责任清晰。

## D-005 HLS/IP 独立 agent，旁路调用

- **决策**：`hls-engineer` 和 `ip-integrator` 是独立 subagent，只在 S0 分类命中时调用。
- **理由**：工具链、失败模式、审查标准与手写 RTL 差异大，塞进 `rtl-designer` 会污染上下文和权限。
- **后果**：v1 只做契约、方法和模板，不跑真实工具。

## D-006 分层验证

- **决策**：定向 + 受约束随机 + SVA + 关键属性有界形式 + 覆盖率。
- **理由**：不同错误类型适合不同手段；单一随机或单一形式都不够。
- **后果**：需要 Python 参考模型、cocotb、sby；验证计划必须先定义方法。

## D-007 Python + cocotb

- **决策**：参考模型、scoreboard、随机约束用 Python；cocotb 驱动 Verilator/Icarus。
- **理由**：迭代快、可读性好、与参考模型同语言；3GB 内存下比 UVM 可行。
- **后果**：时序精确性靠 SVA/形式补；Python 模型必须声明周期精度限制。

## D-008 证据清单制签核

- **决策**：vplan 每条 must-pass 都要有证据；覆盖率只暴露缺口，不单独作为门槛。
- **理由**：覆盖率可以被“容易的用例”刷高，但不能证明 spec 被覆盖。
- **后果**：签核报告必须带命令、路径、seed 或 proof 记录。

## D-009 关键属性有界形式

- **决策**：只证 vplan 标记的 critical 控制属性，带 assumptions、depth、cover trace。
- **理由**：全设计无界证明的成本可能超过 RTL 开发本身。
- **后果**：证明失败先找反例；不能证明则降级为断言 + 定向/随机，并记录残余风险。

## D-010 OpenCode 原生 + rtlctl

- **决策**：subagent 用 OpenCode 原生定义；状态机、校验、gate、工具入口放 `rtlctl`。
- **理由**：agent 做专业判断，脚本做硬约束；避免 agent 自己宣布 gate 通过。
- **后果**：权限配置和 CLI 必须同步维护；gate 命令不进入 agent shell 白名单。

## D-011 分层回归

- **决策**：smoke（定向 + 10 seeds，<2 分钟）/ full（100+ seeds + 形式 + lint + 综合）。
- **理由**：每次全量会拖死迭代；只跑定向会漏随机角落。
- **后果**：失败必须保留 seed/日志/波形；超时按失败处理。

## D-012 SPI Master 样板

- **决策**：用 SPI Master 做单模块贯通，而不是 FIFO 或位宽转换。
- **理由**：寄存器、FSM、分频、4 模式、FIFO、中断齐全，能压出 spec 歧义和验证矩阵。
- **后果**：主链预计 2-3 天跑通；比极简模块大，但比子系统可控。

## D-013 SPI 最小可用但真实

- **决策**：APB3、单 CS、8-bit、4 模式、16 深 TX/RX FIFO、中断、内部 loopback。
- **理由**：保留真实接口和边界，同时把范围压到可交付。
- **后果**：多 CS、DMA、16/32-bit、quad SPI、CDC 明确 out of scope。

## D-014 Skills 按任务细拆

- **决策**：26 个 task-level skills，而不是一角色一个或一个总 skill。
- **理由**：skill 按需加载，细粒度能减少无关上下文；但需要索引和描述维护。
- **后果**：新增任务时同步更新 `docs/skill-index.md` 和 agent prompt。

## D-015 最小权限

- **决策**：读全工程；只写 owner 目录；shell 白名单；无网络；仅 orchestrator 可起子 agent。
- **理由**：防止越权写文件、随意装包、绕过 gate。
- **后果**：agent 需要人安装工具；gate 只能人执行；跨域修改走 patch。

## D-016 阶段目录 + 交付视图

- **决策**：工作区按 S0-S8 分；签核后汇总到 `deliver/<TASK>/`。
- **理由**：阶段目录利于 gate 和归档，交付视图符合常规工程结构。
- **后果**：签核时复制交付物，源文件不移动；交付视图必须自包含。

## D-017 OSS CAD Suite 固定版

- **决策**：使用固定 release 的 OSS CAD Suite，版本和 sha256 写入 `toolchain.lock`。
- **理由**：apt 没有 sby，yosys 版本偏旧；固定套件保证 yosys/sby/verilator/iverilog 一致。
- **后果**：下载约 700MB；用 aria2 多连接；必须校验官方 digest。

## D-018 旁路 v1 只做契约

- **决策**：HLS、IP 复用、存量优化在 v1 只定义角色、skill、输入输出契约和模板。
- **理由**：SPI 样板不走旁路，先保证主链真实跑通，避免每个角色半成品。
- **后果**：旁路 agent 不能声称“已生成/已集成”；等主链稳定后补实现。

## D-019 过程指标为主

- **决策**：记录 gate 耗时、首次仿真通过率、回归墙钟、人工介入、逃逸缺陷；PPA 只作背景。
- **理由**：PPA 受工艺库和工具影响，难归因到流程效率。
- **后果**：`rtlctl report` 从 manifest/gate 时间戳生成基础指标。

## D-020 阻塞即停 + 升级

- **决策**：歧义、工具失败、连续 3 次修复失败 -> 写 blocker、状态 blocked、停止下游。
- **理由**：多 agent 系统最危险的坏行为是“悄悄绕过”，最后报告全绿。
- **后果**：禁止改测试、放宽断言、跳 gate；恢复时从最小复现继续。

## D-021 纵向切片优先

- **决策**：先搭 `rtlctl` 骨架 + 模板 + 主链 5 个 agent，用 SPI 跑通，再补全角色和旁路。
- **理由**：方法论不经过真实任务验证，容易写成“正确的废话”。
- **后果**：文档和 skills 在切片中回写；旁路实现延后。

## D-022 工程路径

- **决策**：工程放在数据盘挂载点下的独立目录，使用 100G 数据盘。
- **理由**：系统盘只剩约 18G，工具链和仿真产物需要空间。
- **后果**：数据盘目录首次创建可能需要 sudo；工程内路径用相对路径，不写死绝对路径。

## D-023 Build 会话显式放行

- **决策**：项目 `opencode.json` 的全局 `edit: deny` 对 `build` agent 加显式 allow override。
- **理由**：全局 deny 会同时锁住日常构建会话；RTL agents 的限制应在各自权限中表达。
- **后果**：修改权限配置后先在临时目录验证，再移回项目，避免自锁。

## D-024 v1 RTL 语言范围

- **决策**：S5 只实现 synthesizable SystemVerilog subset；不在同一个 task 内并行维护 Verilog 和 SV 两份 DUT。
- **理由**：双 DUT 会让 TB 参数化、lint/synth/formal/coverage 和 signoff 证据全部翻倍，并引入行为漂移风险；当前目标是先把单模块主链跑通。
- **后果**：`task.yaml` 的 SV 约束不变。若后续需要 Verilog-2001 交付，另立 `SPI_MASTER_VLG` task，复用 S1-S3，派生 Verilog 端口，并用同一 TB/seed 回归 + 等价性检查。

## D-025 Gate 审核报告与批准权

- **决策**：新增独立 `gate-reviewer`，每次 gate 前用 `rtlctl review` 生成 `reviews/<GATE>-review.md`；报告记录确定性检查、开放问题/waiver、证据路径和 PASS/FAIL 建议。人批准 gate 时用 `--review-report` 把报告路径和 sha256 记入 `gates.yaml`。
- **理由**：把“审”自动化，减少人翻文件的时间；但保留“批”在人手里，避免 orchestrator 或产出者自审自批。
- **后果**：`FAIL` 报告不能进入 gate；gate-reviewer 不写设计文件、不批 gate；agent shell 仍不允许 `rtlctl gate`。审核报告是证据，不是批准。

## D-026 Gate 元数据更正

- **决策**：gate 记录中的 `approved_by` 拼写错误按“元数据更正”处理，不重新批准：修正 `gates.yaml` 与对应阶段 manifest，重算该 gate 的 `manifest_sha256`，在 `note` 中保留旧值 -> 新值、更正日期和“metadata only, approval unchanged”，并刷新 `reviews/<GATE>-review.md` 后重算报告 sha256。
- **理由**：批准事实未变，但拼写错误会让审计无法把批准人与记录对应；重跑 gate 既不可能也不必要。
- **后果**：更正必须由人授权并留痕；后续 stage 的 input snapshot 仍按创建时点保留，不因这次更正而重写；ACCEPT 时以刷新后的 review report 哈希入账。

## D-027 工作流英语、设计文档语言由用户选择

- **决策**：subagent、skills、模板、CLI 等工作流文档固定 English；RTL 设计产物语言由用户在 S0 明确选择，记录在 `task.yaml` 的 `doc_language.design`（`zh-CN` | `en`）。`workflow`/`code`/`review` 固定 `en`，`user_facing` 跟随 `design`。
- **理由**：工作流是跨项目复用资产，英语便于工具链和外部协作；设计文档面向具体项目用户，语言应由用户一开始决定，避免中文团队额外翻译 spec/微架构/签核报告。
- **后果**：`rtlctl init` 增加 `--doc-language`（默认 `zh-CN`，已由 D-029 修订为必填）；中文模板在 `flow/templates/`，英文模板在 `flow/templates/en/`；旧任务不改写；语言确认前不开始 S1。

## D-028 S1-S4 设计拷问

- **决策**：新增 `rtl-design-grilling` skill；S1-S4 在 `ready_for_review` 前按阶段问题清单拷问设计，并写 `grill.md`。`task.yaml` 的 `review_policy.design_grilling: true` 时，`rtlctl review` 会检查该记录；未决项必须进入 `open_questions`。
- **理由**：S1-S4 是需求、架构、微架构和验证计划的确认点，也是返工成本最低的阶段；把“讨论”固化成可审计的问答记录，gate reviewer 才能看到哪些假设被挑战过、哪些风险被接受。
- **后果**：新任务默认开启；旧任务无该字段时不检查、不重写证据；交互式 `grilling` 仍可由人工随时触发，但聊天记录不算证据，必须落盘 `grill.md`。

## D-029 设计语言必须显式询问

- **决策**：D-027 的“默认 `zh-CN`”改为“无默认”。S0 必须先询问用户 RTL 设计产物使用 `zh-CN` 还是 `en`，再执行 `rtlctl init --doc-language ...`；缺少该参数直接报错。
- **理由**：静默默认会让用户在没有选择的情况下得到不合适的语言；工作流文档固定 English，设计产物语言是项目决策，必须由用户明确回答。
- **后果**：`init_task` 在 `doc_language=None` 时抛错；测试覆盖“必须显式选择”；旧任务不改写；`grill.md` 等设计产物跟随 `doc_language.design`。

## D-030 S0 设计访谈 subagent

- **决策**：新增 `design-interviewer` subagent 和 `rtl-design-interview` skill。S0 在 task brief 与设计语言确认后，先由 interviewer 使用内置 `grilling` 和 `rtl-design-grilling` 问题库，一次问一个 RTL 设计意图问题，把问答与决策写入 `S0_intake/interview.md`。`review_policy.design_interview: true` 时，G1/G2/G3 review 检查所有行已 `resolved` 或 `waived`，且问题数不少于 `design_interview_min_questions`（默认 5）。
- **理由**：S1-S4 的 `grill.md` 主要拷问设计与实现决策，但“用户真正想要什么”如果在前面没问清，后续 spec、架构和验证计划都可能方向错误。把访谈固定为 S0 的可审计产物，并在 gate 前强制检查，能减少返工。
- **后果**：新任务默认开启；`S0_intake/interview.md` 由 interviewer 单点所有，orchestrator 只读并同步 open items；旧任务没有该字段时不检查、不重写；聊天记录仍不算证据；交互式 `grilling` 不得替代落盘记录。

## D-031 v0.4 subagent 模型分配

- **决策**：新增 `rtlctl models` 工具和 `rtl-model-assignment` skill。工具从 `opencode models` 读取当前可用模型，按 subagent 角色给出推荐；推荐默认使用该模型可用的最强推理档位（如 `#max` / `#xhigh`），用户可显式选择更低档位。用户逐 agent 确认、修改或跳过后，写入本地 `.opencode/opencode.json` 的 `agents.<id>.model` 和 `.opencode/model-assignments.json`。首次使用由 orchestrator 检查 `unassigned` 并自动触发；后续通过 skill 重分配。
- **理由**：interviewer、spec modeler、RTL coder、signoff auditor 的能力/成本需求不同；provider 访问和预算又是用户机器相关。把选择做成“工具推荐 + 用户决定 + 本地配置”，避免把某个用户的模型选择强加给其他人。
- **后果**：两个本地文件 gitignore，不进入仓库、gate 证据或 release 包；模型 ID 必须匹配 `provider/model[#variant]`；用户跳过时记录 `skipped`，不再反复询问；agent 的 prompt/permissions 不受影响。
