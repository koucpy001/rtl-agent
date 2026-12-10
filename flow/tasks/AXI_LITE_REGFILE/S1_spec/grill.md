# 设计拷问记录：AXI_LITE_REGFILE / S1

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S1_spec` |
| 主持人 | `spec-modeler` |
| 参与人 | `spec-modeler`（自检拷问），G1 由人复核 |
| 日期 | 2026-12-10 |

## 1. 本轮目标

在 G1 前确认以下契约没有歧义，并且每条决议都能落到 `F-xxx`、`regmap.yaml` 和
`model.py`：

- 地址解码、错误响应和优先级。
- W1C、字节选通、同沿置位/清除。
- AXI 通道稳定性、响应时机、one-outstanding。
- 复位值、复位期间行为和复位释放。
- `irq_o` 的组合时序、屏蔽和 `STATUS[1]` 的关系。
- `irq_src_i` 的同步假设和复位释放语义。
- 同沿读写的可见性。
- `CTRL.ENABLE` 是否存在隐藏门控。

## 2. 问题与决议

| ID | 问题 | 回答/证据 | 决议 | 状态 | Owner |
|---|---|---|---|---|---|
| GQ-S1-01 | 8 个映射偏移之外的地址、非对齐地址和高位地址怎么处理？会不会别名到已实现寄存器？ | `regmap.yaml` 的 `address_decode`；`spec.md` `F-020`、`F-021`、`F-022`、`F-049`。只映射 `0x000` 到 `0x01C` 的 8 个 word 偏移；非对齐和未映射地址返回 `DECERR`；无别名。 | 地址解码严格按 8 个偏移；错误地址读数据 0、写无副作用。 | resolved | spec-modeler |
| GQ-S1-02 | 为什么非对齐/未映射用 `DECERR`，RO 写用 `SLVERR`？两者同时成立时谁优先？ | 冻结设计契约明确“misaligned or unmapped -> DECERR”“write to RO -> SLVERR”。地址解码是更早的失败，RO 属性只在地址有效后才检查。`spec.md` `F-027`。 | 地址错误优先；非对齐/未映射即使落在 RO 范围也返回 `DECERR`。 | resolved | spec-modeler |
| GQ-S1-03 | 同一 `aclk` 沿既有 `irq_src_i[i]` 上升沿，又有对 `IRQ_STATUS[i]` 的 W1C 清除，谁赢？清除时源仍为高会怎样？ | 粘滞中断的目标是不丢失事件；`spec.md` `F-039`、`F-042`。同沿置位优先；源保持高时清除后不自行重新置位，必须先低后高。 | 同沿 set wins；清除后源高不重设。 | resolved | spec-modeler |
| GQ-S1-04 | 字节选通如何作用于 32 位寄存器、`CTRL`/`IRQ_STATUS`/`IRQ_ENABLE` 这类子字寄存器、以及 W1C 的上部字节？ | 冻结契约要求“byte strobes apply per byte”。`spec.md` `F-036`、`F-037`、`F-038`。已实现位都在 byte 0；只有 `wstrb[0]=1` 才改变；upper lanes 是保留字节。 | 逐字节应用；子字寄存器只有 lane 0 有效；upper lanes 写忽略。 | resolved | spec-modeler |
| GQ-S1-05 | 对 RO 寄存器写全零 `wstrb`，应该返回 `OKAY`（没有实际写）还是 `SLVERR`（仍然是写 RO）？ | 响应由地址和访问类型决定，不由 `wstrb` 决定；`spec.md` `F-023`、`D-14`。 | 全零 `wstrb` 写 RO 仍返回 `SLVERR`，无副作用。 | resolved | spec-modeler |
| GQ-S1-06 | “READY 不依赖 VALID、BVALID/RVALID 不依赖 BREADY/RREADY、VALID 后载荷稳定”具体怎么落地？ | AXI4-Lite 握手规则；`spec.md` `F-010`、`F-011`、`F-012`、`F-046`。READY 由内部空闲/占用状态驱动；B/R VALID 由响应状态驱动；载荷在 VALID 且未 READY 时保持。 | READY 和 B/R VALID 均为状态驱动，无组合 VALID/READY 依赖；阻塞时载荷稳定。 | resolved | spec-modeler |
| GQ-S1-07 | 复位期间 READY、BVALID、RVALID、BRESP、RRESP、RDATA、`irq_o` 是什么值？事务中途复位怎么办？释放后要等几个周期？ | `spec.md` `F-003` 到 `F-007`、`D-09`、`D-12`。READY=1，BVALID/RVALID=0，响应载荷=0，`irq_o=0`；事务中止、无响应；释放后立即可接受请求。 | READY 复位为 1；VALID 复位为 0；事务中止；无恢复等待。 | resolved | spec-modeler |
| GQ-S1-08 | `irq_o` 是组合还是寄存器？它和 `STATUS[1]` 是同一时刻的值吗？被屏蔽时状态位还置位吗？ | 冻结契约：`irq_o = |(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])`，组合。`spec.md` `F-043`、`F-044`、`D-16`。`STATUS[1]` 读当前 `irq_o`；屏蔽只影响 `irq_o`，不影响 `IRQ_STATUS` 置位。 | `irq_o` 组合、无过滤；`STATUS[1]` 是当前值；屏蔽只影响输出。 | resolved | spec-modeler |
| GQ-S1-09 | “one outstanding transaction”是一个总事务，还是一个写加一个读？读写能否同时未完成？ | `task.yaml` 明确“独立 AW/W/B 与 AR/R 通道，单 outstanding”；AXI4-Lite 读写通道独立。`spec.md` `F-015`、`F-016`、`D-08`。 | 最多一个写事务 + 一个读事务同时未完成；同通道不得有第二个；读写可并发。 | resolved | spec-modeler |
| GQ-S1-10 | `irq_src_i` 是同步还是异步？如果异步，是否需要同步器？复位释放时源为高算不算上升沿？ | `task.yaml` 将 CDC 列为 out of scope；`spec.md` `F-009`、`F-045`、`D-05`、`D-18`。假设外部保证同步；不插入同步器；复位后 `prev=0`，首个高电平采样视为上升沿。 | 同步假设；无 CDC；复位释放高电平视为上升沿。 | resolved | spec-modeler |
| GQ-S1-11 | 同一 `aclk` 沿读和写访问同一地址，读返回旧值还是新值？同沿 W1C 清除或 IRQ 上升沿会影响读吗？ | `spec.md` `F-018`、`D-11`。读数据在握手沿采样沿前状态；采用 read-before-write 和 read-before-event，避免写透传和事件透传。 | 读返回沿前值；同沿写、W1C 清除或 IRQ 上升沿都不改变读值。 | resolved | spec-modeler |
| GQ-S1-12 | `CTRL.ENABLE` 到底控制什么？会不会门控 AXI 访问、W1C 或 `irq_o`？ | 冻结寄存器映射只定义 `STATUS[0]=CTRL.enable`，没有定义其他门控；`spec.md` `F-040`、`D-06`。 | `CTRL.ENABLE` 只是状态位，不门控任何功能。 | resolved | spec-modeler |
| GQ-S1-13 | 响应延迟是固定还是可变？写副作用和 BVALID 的精确时刻是什么？读数据在哪个沿采样？ | 简单寄存器文件无处理流水线；`spec.md` `F-017`、`D-10`。写副作用在 AW/W 较晚握手沿；`bvalid` 下一周期；读数据在 AR 沿采样；`rvalid` 下一周期；固定 1 周期。 | 固定 1 周期响应；无等待状态；副作用时刻明确。 | resolved | spec-modeler |
| GQ-S1-14 | 保留位读什么、写什么？软件能否通过写保留位改变行为？保留地址是否返回 `OKAY`？ | `regmap.yaml` 的 `reserved` 和 `reserved_regions`；`spec.md` `F-020`、`F-031`、`F-033`、`F-034`、`F-049`。保留位读 0、写忽略；保留地址 `DECERR`。 | 保留位只读 0；保留地址 `DECERR`；无别名。 | resolved | spec-modeler |
| GQ-S1-15 | W1C 写 0 会清除吗？读 `IRQ_STATUS` 会清除吗？W1C 能否把位从 0 置 1？ | 冻结 W1C 语义；`spec.md` `F-033`、`F-038`、`F-048`、`D-15`。写 0 保持；读不清除；写不能置位。 | W1C 只清除、不清除于读、不能置位。 | resolved | spec-modeler |
| GQ-S1-16 | `DECERR`/`SLVERR` 是否会影响 `IRQ_STATUS`、`IRQ_ENABLE` 或 `irq_o`？ | 中断块只跟踪 `irq_src_i` 上升沿；`spec.md` `F-047`、`D-19`。错误响应不改变中断状态。 | 错误响应与中断完全隔离。 | resolved | spec-modeler |
| GQ-S1-17 | 写 `ID`/`VERSION` 会不会改变常量？读相邻地址会不会影响？ | `regmap.yaml` 的 RO 定义；`spec.md` `F-028`、`F-029`、`D-17`。写返回 `SLVERR`，值不变；常量不受地址访问影响。 | 常量只读；写 `SLVERR`；无副作用。 | resolved | spec-modeler |
| GQ-S1-18 | 复位释放后 `irq_src_i` 已经为高，会丢事件吗？ | `spec.md` `F-045`、`D-18`。复位后 `prev_irq_src=0`；首个采样沿的高电平被视为上升沿。 | 不丢事件；首个高电平采样置位。 | resolved | spec-modeler |

## 3. 未决项

无。所有影响接口、寄存器映射、响应策略和中断语义的问题都已解决并记录在
`open_questions.md`。`manifest.yaml` 的 `open_questions` 和 `blockers` 为空。

## 4. 因拷问而改变的决议

- **需求：** 明确 `F-015` 的 one-outstanding 是“一个写 + 一个读”，不是“全局
  一个事务”；明确 `F-018` 的同沿读写为 read-before-write；明确 `F-039` 的
  同沿置位优先。
- **接口/寄存器：** 没有改变冻结的端口、地址映射或寄存器字段。补充了
  `CTRL.ENABLE` 不门控任何功能、`awprot`/`arprot` 忽略、`STATUS[1]` 是当前
  `irq_o` 的明确说明。
- **架构/微架构：** 无。S1 只冻结可观察行为，不规定状态机编码或寄存器实现。
- **验证计划：** 需要在 S4 覆盖：非对齐/未映射错误、RO 写、字节选通全组合、
  W1C 同沿置位、清除后源保持高、复位释放源高、读写并发、B/R 背压稳定性、
  同沿读写、`CTRL.ENABLE` 不门控。

## 5. 对 Gate 的影响

G1 审核必须检查：

- `spec.md`、`regmap.yaml`、`model.py`、`open_questions.md` 之间的地址、访问、
  复位值和错误响应一致。
- `F-001` 到 `F-050` 每条都有来源和可观察行为，追踪表没有空项。
- `regmap.yaml` 的保留位、保留地址、W1C 和中断定义与 `spec.md` 一致。
- `model.py` 自检通过，`evidence/model_selftest.log` 存在且为 PASS。
- `open_questions` 和 `blockers` 为空；`grill.md` 存在。
- 任何接口/寄存器变更都必须回到 G1；S2/S3 不得改变本契约。

G2 需要确认微架构没有改变 G1 接口；G3 需要从 `F-001` 到 `F-050` 派生验证项，
特别是错误响应、W1C 同沿、复位释放和 one-outstanding 场景。
