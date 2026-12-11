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
- W1C、字节选通、同沿同步置位/清除。
- AXI 通道稳定性、2-cycle 写/读响应、read-after-write T/T+1、约 3 cycles/事务、
  1W+1R 并发和 one-outstanding。
- 内部 2FF reset synchronizer、READY=0 窗口、pipeline reset、复位期间事务中止。
- `irq_src_i` 的异步 level-sensitive 语义、2FF synchronizer、第二级边沿检测、
  复位后 arming 和高穿复位。
- `irq_o` 的组合时序、屏蔽和 `STATUS[1]` 的关系。
- 同沿读写/IRQ 事件的可见性。
- `CTRL.ENABLE` 是否存在隐藏门控。
- 新 `ID`/`VERSION` 常量。

## 2. 问题与决议

| ID | 问题 | 回答/证据 | 决议 | 状态 | Owner |
|---|---|---|---|---|---|
| GQ-S1-01 | 8 个映射偏移之外的地址、非对齐地址和高位地址怎么处理？会不会别名到已实现寄存器？ | `regmap.yaml` 的 `address_decode`；`spec.md` `F-020`、`F-021`、`F-022`、`F-049`。只映射 `0x000` 到 `0x01C` 的 8 个 word 偏移；非对齐和未映射地址返回 `DECERR`；无别名。 | 地址解码严格按 8 个偏移；错误地址读数据 0、写无副作用。 | resolved | spec-modeler |
| GQ-S1-02 | 为什么非对齐/未映射用 `DECERR`，RO 写用 `SLVERR`？两者同时成立时谁优先？ | 冻结设计契约明确“misaligned or unmapped -> DECERR”“write to RO -> SLVERR”。地址解码是更早的失败，RO 属性只在地址有效后才检查。`spec.md` `F-027`。 | 地址错误优先；非对齐/未映射即使落在 RO 范围也返回 `DECERR`。 | resolved | spec-modeler |
| GQ-S1-03 | 同一 `aclk` 沿既有同步后的 `irq_src_i[i]` 置位事件，又有对 `IRQ_STATUS[i]` 的 W1C 清除，谁赢？清除时源仍为高会怎样？ | 粘滞中断的目标是不丢失事件；`spec.md` `F-039`、`F-042`、`F-051`、`D-04`。同步置位优先；源保持高时清除后不自行重新置位，必须先回到低再出现新的同步 0→1。 | 同沿同步 set wins；清除后同步源高不重设。 | resolved | spec-modeler |
| GQ-S1-04 | 字节选通如何作用于 32 位寄存器、`CTRL`/`IRQ_STATUS`/`IRQ_ENABLE` 这类子字寄存器、以及 W1C 的上部字节？ | 冻结契约要求“byte strobes apply per byte”。`spec.md` `F-036`、`F-037`、`F-038`。已实现位都在 byte 0；只有 `wstrb[0]=1` 才改变；upper lanes 是保留字节。 | 逐字节应用；子字寄存器只有 lane 0 有效；upper lanes 写忽略。 | resolved | spec-modeler |
| GQ-S1-05 | 对 RO 寄存器写全零 `wstrb`，应该返回 `OKAY`（没有实际写）还是 `SLVERR`（仍然是写 RO）？ | 响应由地址和访问类型决定，不由 `wstrb` 决定；`spec.md` `F-023`、`D-14`。 | 全零 `wstrb` 写 RO 仍返回 `SLVERR`，无副作用。 | resolved | spec-modeler |
| GQ-S1-06 | “READY 不依赖 VALID、BVALID/RVALID 不依赖 BREADY/RREADY、VALID 后载荷稳定”具体怎么落地？内部复位期间 READY 是什么？ | AXI4-Lite 握手规则；`spec.md` `F-010`、`F-011`、`F-012`、`F-046`、`F-052`。READY 由内部空闲/占用状态驱动；内部复位期间强制 0；B/R VALID 由响应状态驱动；载荷在 VALID 且未 READY 时保持。 | READY 和 B/R VALID 均为状态驱动；内部复位 READY=0；无组合 VALID/READY 依赖。 | resolved | spec-modeler |
| GQ-S1-07 | 内部复位期间 READY、BVALID、RVALID、BRESP、RRESP、RDATA、`irq_o` 是什么值？事务中途复位怎么办？释放后要等几个周期？ | `spec.md` `F-003` 到 `F-007`、`F-052`、`D-09`、`D-12`、`D-22`。内部复位 READY=0，BVALID/RVALID=0，响应载荷=0，`irq_o=0`；2FF reset synchronizer 释放延迟 2 个 `aclk` 边沿；事务中止、无响应；释放后 READY=1。 | 内部复位 READY=0；2FF 同步释放；事务中止；释放后 READY=1。 | resolved | spec-modeler |
| GQ-S1-08 | `irq_o` 是组合还是寄存器？它和 `STATUS[1]` 是同一时刻的值吗？被屏蔽时状态位还置位吗？观察点在哪？ | 冻结契约：`irq_o = |(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])`，组合。`spec.md` `F-043`、`F-044`、`F-054`、`D-16`、`D-26`。`STATUS[1]` 读 T+1 采样的 `irq_o`；屏蔽只影响 `irq_o`，`IRQ_STATUS` 仍置位；更新 `IRQ_STATUS`/`IRQ_ENABLE` 的 `aclk` 沿后组合 `irq_o` 立即反映新值，TB 在沿后采样；T 的更新对 `STATUS` 读可见，T+1 的更新为 pre-edge。 | `irq_o` 组合、无过滤；`STATUS[1]` 是 T+1 采样值；屏蔽状态仍置位；沿后观察。 | resolved | spec-modeler |
| GQ-S1-09 | “one outstanding transaction”是一个总事务，还是一个写加一个读？读写能否同时未完成？ | `task.yaml` 明确“独立 AW/W/B 与 AR/R 通道，1 写 + 1 读可并发”；AXI4-Lite 读写通道独立。`spec.md` `F-015`、`F-016`、`D-08`。 | 最多一个写事务 + 一个读事务同时未完成；同通道不得有第二个；读写可并发。 | resolved | spec-modeler |
| GQ-S1-10 | `irq_src_i` 是同步还是异步？level 还是 pulse？2FF 深度？复位释放时高电平算上升沿吗？ | `task.yaml:constraints.cdc`、`task_brief.md` §5/§7；`spec.md` `F-009`、`F-045`、`F-051`、`F-053`、`D-05`、`D-21`、`D-23`、`D-24`。异步 level-sensitive、高有效、无最小脉宽；2FF；某个 bit 高穿复位只阻止该 bit，其他低 bit 正常 armed；该 bit 先低后高才置位。 | 异步 level-sensitive；2FF；per-bit 高穿复位忽略；先低后高才置位。 | resolved | spec-modeler |
| GQ-S1-11 | 同一 `aclk` 沿读和写访问同一地址，读返回旧值还是新值？同沿 W1C 清除或同步 IRQ 置位会影响读吗？ | `spec.md` `F-018`、`D-11`。读 AR 沿为 T，数据在 T+1 采样；采用 read-after-write at the AR edge：T 的写/W1C/IRQ 置位对读可见；T+1 的写/W1C/IRQ 置位为 pre-edge 旧值。 | 读返回 T 的新值；T+1 的写为 pre-edge 旧值。 | resolved | spec-modeler |
| GQ-S1-12 | `CTRL.ENABLE` 到底控制什么？会不会门控 AXI 访问、W1C 或 `irq_o`？ | 冻结寄存器映射只定义 `STATUS[0]=CTRL.enable`，没有定义其他门控；`spec.md` `F-040`、`D-06`。 | `CTRL.ENABLE` 只是状态位，不门控任何功能。 | resolved | spec-modeler |
| GQ-S1-13 | 响应延迟是固定还是可变？写副作用、BVALID、读数据和 RVALID 的精确时刻是什么？ | `task.yaml:constraints.timing`、`spec.md` `F-017`、`F-055`、`F-056`、`D-10`、`D-27`。写副作用 T、`bvalid` T+2；读地址 T、读数据 T+1、`rvalid` T+2；固定 2-cycle，约 3 cycles/事务。 | 固定 2-cycle 响应；无额外等待状态；T/T+1/T+2 明确。 | resolved | spec-modeler |
| GQ-S1-14 | 保留位读什么、写什么？软件能否通过写保留位改变行为？保留地址是否返回 `OKAY`？ | `regmap.yaml` 的 `reserved` 和 `reserved_regions`；`spec.md` `F-020`、`F-031`、`F-033`、`F-034`、`F-049`。保留位读 0、写忽略；保留地址 `DECERR`。 | 保留位只读 0；保留地址 `DECERR`；无别名。 | resolved | spec-modeler |
| GQ-S1-15 | W1C 写 0 会清除吗？读 `IRQ_STATUS` 会清除吗？W1C 能否把位从 0 置 1？ | 冻结 W1C 语义；`spec.md` `F-033`、`F-038`、`F-048`、`D-15`。写 0 保持；读不清除；写不能置位。 | W1C 只清除、不清除于读、不能置位。 | resolved | spec-modeler |
| GQ-S1-16 | `DECERR`/`SLVERR` 是否会影响 `IRQ_STATUS`、`IRQ_ENABLE` 或 `irq_o`？ | 中断块只跟踪 2FF 同步后的 `irq_src_i` 0→1；`spec.md` `F-047`、`D-19`。错误响应不改变中断状态。 | 错误响应与中断完全隔离。 | resolved | spec-modeler |
| GQ-S1-17 | 写 `ID`/`VERSION` 会不会改变常量？新常量是什么？读相邻地址会不会影响？ | `regmap.yaml` 的 RO 定义；`spec.md` `F-028`、`F-029`、`D-17`、`D-25`。`ID=0x4158_494C`、`VERSION=0x0001_0000`；写返回 `SLVERR`，值不变。 | 常量只读；写 `SLVERR`；无副作用。 | resolved | spec-modeler |
| GQ-S1-18 | 复位释放后某个 `irq_src_i` bit 已经为高，会丢事件或阻塞其他 bit 吗？ | `spec.md` `F-045`、`F-053`、`D-18`、`D-23`。复位后每 bit 独立 unarmed；该 bit 高穿复位只阻止该 bit；其他同步为低的 bit 正常 armed；该 bit 必须先回到低，使 2FF 稳定并完成该 bit arming，再拉高才置位。 | 只阻止该 bit；其他 bit 正常；该 bit 先低后高才产生新事件。 | resolved | spec-modeler |
| GQ-S1-19 | 为什么 IRQ synchronizer 固定为 2FF，而不是 1FF 或 3FF？ | `task.yaml:constraints.cdc` 锁定 2FF；1FF 不足以降低亚稳态风险，3FF 增加延迟但无额外需求；`spec.md` `F-051`、`D-21`、`A16`。 | 固定 2FF，不做参数化。 | resolved | spec-modeler |
| GQ-S1-20 | 为什么边沿检测在第二级 `ff2` 与 `ff2_q`，而不是原始输入或 `ff1`？IRQ 延迟是多少？ | 原始输入和 `ff1` 可能仍含亚稳态；`ff2` 是同步后的稳定值；`ff2 & ~ff2_q` 只产生一次同步 0→1；`ff2` 在输入高后 2 个 `aclk` 采样变高，已 armed 时 raw high 到 status set 约 2-3 个 `aclk` 周期；`spec.md` `F-051`、`D-21`。 | 只在 `ff2`/`ff2_q` 上做边沿检测；status set 约 2-3 拍。 | resolved | spec-modeler |
| GQ-S1-21 | 复位期间的高电平为什么忽略？真实 pending 中断会不会丢失？一个 bit 高会不会阻塞其他 bit？ | 高穿复位若直接置位会产生 phantom interrupt；arming 要求先观察低再允许置位；只阻止该 bit，其他低 bit 正常 armed；该 bit 的真实请求必须在复位后重新拉低再拉高；`spec.md` `F-053`、`D-18`、`D-23`。 | 该 bit 高穿复位忽略；其他 bit 正常；该 bit 需先低后高。 | resolved | spec-modeler |
| GQ-S1-22 | arming 是全局还是 per-bit？需要多久？复位释放时某 bit 输入为低会怎样？ | `arm_count` 是全局 2 拍 startup counter；复位释放后从 0 开始，前两个沿只递增，第三个沿起每 bit i 在当前 `aclk` 沿的 `ff2[i]==0` 时独立 `armed[i]=1`（非 next-state）；低电平 bit 按正常 2FF 延迟 armed；高电平 bit 只阻塞自己；`spec.md` `F-053`、`D-23`、`model.py` per-bit test。 | per-bit arming；全局 startup counter；第三个沿起评估当前 `ff2`；一个高 bit 不阻塞其他 bit。 | resolved | spec-modeler |
| GQ-S1-23 | 为什么需要 2FF reset synchronizer？为什么内部复位期间 READY=0？ | `aresetn` 异步置位、同步释放可避免复位释放亚稳态；2FF 释放延迟 2 个 `aclk` 边沿；内部复位期间 READY=0 防止握手进入未复位完成状态；`spec.md` `F-003`、`F-052`、`D-22`。 | 2FF reset synchronizer；内部复位 READY=0。 | resolved | spec-modeler |
| GQ-S1-24 | READY 窗口内主机看到什么？事务能在内部复位期间完成吗？ | 内部复位期间 READY=0、BVALID/RVALID=0、载荷=0；事务中止、无 B/R；主机在内部复位释放后重试；`spec.md` `F-005`、`F-006`、`F-052`、`D-09`、`D-12`。 | 内部复位无握手/无响应；释放后 READY=1。 | resolved | spec-modeler |
| GQ-S1-25 | 为什么 `irq_src_i` 是 level-sensitive 而不是 pulse？没有最小脉宽要求是否安全？ | 源可以保持高；软件用 W1C 清除；2FF + 边沿检测把同步 0→1 转为粘滞置位；高保持只置位一次；`spec.md` `F-045`、`F-053`、`D-24`。 | level-sensitive、高有效、无最小脉宽。 | resolved | spec-modeler |
| GQ-S1-26 | 新 `ID`/`VERSION` 常量是否改变地址映射或访问属性？ | 只改变常量值：`ID=0x4158_494C`、`VERSION=0x0001_0000`；偏移、RO、写 `SLVERR` 不变；`spec.md` `F-004`、`F-028`、`F-029`、`D-25`。 | 常量值更新；映射/访问不变。 | resolved | spec-modeler |
| GQ-S1-27 | 屏蔽状态仍置位的意义是什么？`IRQ_ENABLE=0` 到底屏蔽什么？ | `IRQ_ENABLE` 只屏蔽 `irq_o`；`IRQ_STATUS` 仍可置位供软件轮询；W1C/读/sticky 与使能无关；`spec.md` `F-044`、`F-054`、`D-26`。 | 只屏蔽 `irq_o`；状态仍置位。 | resolved | spec-modeler |
| GQ-S1-28 | 怎么证明 per-bit arming？bit3 高穿复位时 bits0-2 还能工作吗？ | `model.py` 自检：bit3 保持高、bits0-2 为低时，`armed=[True, True, True, False]`；bits0-2 脉冲置位 `0b0111`；bit3 仍 blocked；bit3 回到低后 `armed[3]=True`，再拉高只置位 `0b1000`；`spec.md` `F-053`、`D-23`。 | per-bit 测试通过；一个高 bit 不阻塞其他 bit。 | resolved | spec-modeler |
| GQ-S1-29 | 2-cycle latency 的精确阶段是什么？为什么固定 2 拍？ | `spec.md` `F-055`、`F-056`、`D-27`；`model.py` `WRITE_LATENCY=2`、`READ_LATENCY=2`。写：副作用 T、`bvalid` T+2；读：AR T、数据 T+1、`rvalid` T+2；无额外等待状态，TB 建模周期。 | 固定 2-cycle 流水线；写 T→T+2，读 T→T+1→T+2。 | resolved | spec-modeler |
| GQ-S1-30 | 同沿读写为什么是 read-after-write？T/T+1 可见性怎么定义？ | `task.yaml:constraints.timing`、`task_brief.md` §5/§7；`spec.md` `F-018`、`D-11`。AR 在 T，数据在 T+1 采样；T 的写对读可见；T+1 的写与采样同沿发生，读返回 pre-edge 旧值。用户选定 read-after-write，不再使用 read-before-write。 | read-after-write at the AR edge；T 可见，T+1 pre-edge。 | resolved | spec-modeler |
| GQ-S1-31 | Throughput 和 outstanding 是多少？为什么约 3 cycles/事务/通道？ | `spec.md` `F-015`、`F-057`、`D-28`。1W+1R 并发，同通道 1 outstanding；T+2 响应、T+3 接受下一请求；每通道约 3 周期，合计峰值约 2 事务/3 周期。 | 1W+1R 并发；每通道约 3 cycles/事务。 | resolved | spec-modeler |
| GQ-S1-32 | Pipeline reset 怎么处理？内部复位时在途事务会怎样？ | `spec.md` `F-052`、`F-055`、`F-056`、`D-27`。内部复位清写响应/读数据流水线寄存器，READY=0、B/R=0；在途事务中止且无 B/R；释放后 READY=1，主机重试。 | 内部复位清流水线；在途事务无响应中止。 | resolved | spec-modeler |
| GQ-S1-33 | 为什么不再用 read-before-write？W1C/IRQ set 在 T/T+1 的可见性如何？ | `task.yaml:constraints.timing`、`spec.md` `F-018`、`D-11`；`model.py` 自检。用户选定 read-after-write；T 的 W1C/IRQ set 对 T 读可见；T+1 的 W1C/IRQ set 为 pre-edge。模型用 `write()` 后再 `read()` 表示同沿可见，`read()` 后再 `write()` 表示 T+1 pre-edge。 | read-after-write；T 可见，T+1 pre-edge。 | resolved | spec-modeler |

## 3. 未决项

无。所有影响接口、寄存器映射、响应策略和中断语义的问题都已解决并记录在
`open_questions.md`。`manifest.yaml` 的 `open_questions` 和 `blockers` 为空。

## 4. 因拷问而改变的决议

- **需求：** 明确 `F-015` 的 one-outstanding 是“一个写 + 一个读”；明确 `F-018`
  的同沿读写为 read-after-write at the AR edge；明确 `F-039` 的同沿同步置位
  优先；新增 `F-051`（IRQ 2FF + 第二级边沿检测）、`F-052`（2FF reset
  synchronizer / READY 窗口）、`F-053`（per-bit reset arming / 高穿复位只阻止
  该 bit）、`F-054`（屏蔽状态仍置位）、`F-055`（读流水线 AR T、数据 T+1、
  RVALID T+2）、`F-056`（写流水线副作用 T、BVALID T+2）、`F-057`
  （约 3 cycles/事务/通道、1W+1R 并发）。
- **接口/寄存器：** 端口、地址映射、字段和错误策略不变；`ID` 常量保持
  `0x4158_494C`，`VERSION` 保持 `0x0001_0000`；响应时序从 1-cycle 改为
  2-cycle read-after-write。
- **架构/微架构：** 明确两条 2FF 路径：`irq_src_i -> ff1 -> ff2` 和内部复位
  释放；`ff2` vs `ff2_q` 边沿检测；reset 后每 bit 独立 unarmed，`arm_count` 为
  全局 2 拍 startup counter；arming 在当前 `aclk` 沿评估当前 `ff2`，不使用
  next-state 值。S1 不规定状态机编码。
- **验证计划：** 需要在 S4 覆盖：非对齐/未映射错误、RO 写、字节选通全组合、
  W1C 同沿同步置位、清除后同步源保持高、per-bit 高穿复位（一个 bit 高不阻塞
  其他 bit）、低电平 bit 独立 arming、2FF 延迟、高电平保持不重触发、屏蔽状态
  仍置位、内部复位 READY=0 窗口、2-cycle 写/读流水线、read-after-write 的
  T/T+1 可见性、约 3 cycles/事务/通道、1W+1R 并发、B/R 背压稳定性、同沿读写、
  `CTRL.ENABLE` 不门控。

## 5. 对 Gate 的影响

G1 审核必须检查：

- `spec.md`、`regmap.yaml`、`model.py`、`open_questions.md` 之间的地址、访问、
  复位值、错误响应和 IRQ 同步/arming 语义一致。
- `F-001` 到 `F-057` 每条都有来源和可观察行为，追踪表没有空项。
- `regmap.yaml` 的保留位、保留地址、W1C、2FF synchronizer、reset synchronizer、
  2-cycle write/read timing 和中断定义与 `spec.md` 一致。
- `model.py` 自检通过，`evidence/model_selftest.log` 存在且为 PASS。
- `open_questions` 和 `blockers` 为空；`grill.md` 存在。
- 任何接口/寄存器变更都必须回到 G1；S2/S3 不得改变本契约。

G2 需要确认微架构没有改变 G1 接口，并检查 2-cycle 写/读流水线、两条 2FF 路径、
`ff2_q` 边沿检测、per-bit arming 和内部复位释放；G3 需要从 `F-001` 到 `F-057`
派生验证项，特别是 2-cycle 响应、read-after-write T/T+1、约 3 cycles/事务、
1W+1R 并发、2FF 同步、per-bit reset arming 和 READY 窗口场景。
