# 待决问题与决策记录：AXI_LITE_REGFILE / S1

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S1_spec` |
| Gate | `G1` |
| Owner | `spec-modeler` |
| Status | 无未决问题；全部决策已记录 |
| Mirrored in | `flow/tasks/AXI_LITE_REGFILE/S1_spec/manifest.yaml` |

本文档记录 S1 阶段需要明确的设计决策。S0 简报和冻结设计契约已经给出接口、
寄存器映射和错误策略；本文档只记录这些输入的落地方式，以及输入没有逐字规定、
但实现和验证必须一致的行为细节。

**未决问题：0。** `manifest.yaml` 的 `open_questions` 为空，`blockers` 为空。
G1 之后若需要改变接口信号、地址映射、寄存器字段、错误响应策略或中断语义，必须
重新走 G1 审核。

---

## 1. 决策摘要

| ID | 主题 | 决议 | 影响 | 状态 |
|---|---|---|---|---|
| `D-01` | 地址解码与错误优先级 | 只映射 8 个 word 偏移；非对齐/未映射 `DECERR`；地址错误优先于 RO 写 `SLVERR`；无别名 | `F-020`、`F-021`、`F-022`、`F-027`、`F-049` | resolved |
| `D-02` | RO 写响应 | `ID`、`STATUS`、`VERSION` 写返回 `SLVERR`，无副作用；全零 `wstrb` 也返回 `SLVERR` | `F-023`、`F-047` | resolved |
| `D-03` | W1C 上部 bits 与字节选通 | `IRQ_STATUS[3:0]` 为 W1C；`[31:4]` 读 0、写忽略；只有 `wstrb[0]` 影响已实现位；写 1 清除、写 0 保持；写不能置位；读不清除 | `F-033`、`F-037`、`F-038`、`F-048` | resolved |
| `D-04` | W1C 与同步后的 IRQ 置位同沿 | 同步置位优先；同沿清除后状态位仍为 1 | `F-039` | resolved |
| `D-05` | `irq_src_i` 类型、2FF 与复位 arming | 异步 level-sensitive、高有效、无最小脉宽；2FF synchronizer；复位后每 bit 独立 arming；某 bit 高穿复位只阻止该 bit | `F-041`、`F-045`、`F-051`、`F-053` | resolved |
| `D-06` | `CTRL.ENABLE` 语义 | 只是状态位；不门控 AXI、寄存器、W1C 或 `irq_o`；只影响 `STATUS[0]` | `F-040` | resolved |
| `D-07` | `awprot`/`arprot` | 忽略；不做特权/安全检查；不因 PROT 产生错误 | `F-008` | resolved |
| `D-08` | One outstanding 定义 | 最多一个写事务和一个读事务同时未完成；读写通道独立；同通道响应完成前不接受第二个请求 | `F-015`、`F-016` | resolved |
| `D-09` | 内部复位 READY 窗口 | 内部复位期间 READY=0、BVALID/RVALID=0；内部 `rst_n` 2FF 同步释放后 READY=1 | `F-005`、`F-007`、`F-010`、`F-052` | resolved |
| `D-10` | 2-cycle 响应延迟与副作用时刻 | 写副作用在 AW/W 较晚握手沿 T；`bvalid` T+2；读地址 T、读数据 T+1、`rvalid` T+2；固定 2 周期；内部复位期间无响应 | `F-017`、`F-055`、`F-056`、`F-057` | resolved |
| `D-11` | read-after-write at the AR edge | T 的写对 AR 在 T、数据在 T+1 采样的读可见；T+1 的写为 pre-edge 旧值；W1C/IRQ 置位同理 | `F-018` | resolved |
| `D-12` | 内部复位期间事务 | 2FF reset synchronizer；内部复位期间 READY=0；中止未完成事务；无 B/R；IRQ 同步器/每 bit arming 复位；主机重试 | `F-006`、`F-052` | resolved |
| `D-13` | 保留位与保留地址 | 保留位读 0、写忽略、软件不能置 1；未映射/非对齐地址 `DECERR`；无别名 | `F-020`、`F-022`、`F-031`、`F-033`、`F-034`、`F-049` | resolved |
| `D-14` | 全零 `wstrb` 写 | 映射 RW/W1C 返回 `OKAY` 且无状态变化；映射 RO 返回 `SLVERR` 且无状态变化 | `F-023`、`F-024`、`F-036` | resolved |
| `D-15` | 读 `IRQ_STATUS` 与 W1C 方向 | 读不清除；W1C 只能清除，不能置位；无读副作用 | `F-033`、`F-038`、`F-048` | resolved |
| `D-16` | `STATUS[1]` 与 `irq_o` | `STATUS[1]` 是当前组合 `irq_o`，不是粘滞副本；在 AR 采样沿反映当时值 | `F-032`、`F-043`、`F-044` | resolved |
| `D-17` | `ID`/`VERSION` 常量 | `ID=0x4158_494C`；`VERSION=0x0001_0000`；RO；写 `SLVERR`；不因地址访问改变 | `F-028`、`F-029` | resolved |
| `D-18` | 复位 arming 与高穿复位 | 复位后每 bit unarmed；每 bit 同步输入先低才 armed；某 bit 高电平只阻止该 bit；先低后高才置位 | `F-045`、`F-053` | resolved |
| `D-19` | 错误响应与中断隔离 | `DECERR`/`SLVERR` 不改变 `IRQ_STATUS`、`IRQ_ENABLE` 或 `irq_o` | `F-047` | resolved |
| `D-20` | 单时钟与受控 CDC | 只使用 `aclk`；仅 `irq_src_i` 2FF 和 reset 2FF；无其他 CDC/同步器/异步 FIFO | `F-002`、`F-009`、`F-050` | resolved |
| `D-21` | IRQ 2FF + 第二级边沿检测 | `irq_src_i -> ff1 -> ff2`；`ff2` vs `ff2_q` 0→1；原始输入/`ff1` 不直接置位 | `F-041`、`F-051` | resolved |
| `D-22` | 2FF reset synchronizer 与 READY 窗口 | `aresetn` 异步拉低内部 `rst_n`；2FF 同步释放；内部复位 READY=0；释放后 READY=1 | `F-003`、`F-005`、`F-052` | resolved |
| `D-23` | per-bit armed/startup | reset 后每 bit unarmed；全局 2 拍 startup counter；前两个沿只递增，第三个沿起每 bit 在当前 `ff2[i]=0` 时 armed（非 next-state）；某 bit 高穿复位只阻止该 bit | `F-053` | resolved |
| `D-24` | Level-sensitive vs pulse | `irq_src_i` 是 level-sensitive 高有效；无最小脉宽；W1C 清除；不是 pulse 输入 | `F-045`、`F-053` | resolved |
| `D-25` | 新常量 | `ID=0x4158_494C`；`VERSION=0x0001_0000` | `F-004`、`F-028`、`F-029` | resolved |
| `D-26` | 屏蔽状态仍置位 | `IRQ_ENABLE=0` 不阻止 `IRQ_STATUS` 置位；只屏蔽 `irq_o` | `F-044`、`F-054` | resolved |
| `D-27` | 2-cycle 流水线阶段 | 写：副作用 T、`bvalid` T+2；读：AR T、数据 T+1、`rvalid` T+2；内部复位清流水线寄存器 | `F-055`、`F-056` | resolved |
| `D-28` | Throughput / outstanding | 1W+1R 并发；同通道 1 outstanding；约 3 cycles/事务/通道 | `F-015`、`F-057` | resolved |

---

## 2. 关键决策说明

### D-01 地址解码与错误优先级

**决议：**

- 12 位字节地址；只有 `addr[1:0] == 2'b00` 且偏移为
  `0x000`、`0x004`、`0x008`、`0x00C`、`0x010`、`0x014`、`0x018`、`0x01C`
  的访问是映射访问。
- 非对齐读/写返回 `DECERR`，读数据为 `0`，写无副作用。
- 未映射的对齐读/写返回 `DECERR`，读数据为 `0`，写无副作用。
- 地址解码错误优先于只读写错误：若地址非对齐或未映射，即使高位落在 RO 寄存器
  范围，也返回 `DECERR` 而不是 `SLVERR`。
- 不做地址别名。`0x020` 到 `0xFFF` 的对齐地址全部未映射。

**依据：** 冻结设计契约的地址解码和错误响应规则；`regmap.yaml` 的
`address_decode`；`spec.md` `F-020`、`F-021`、`F-022`、`F-027`、`F-049`。

**可观察行为：** 读 `0x001` 返回 `(0, DECERR)`；写 `0x001` 返回 `DECERR` 且
`SCRATCH` 不变；读 `0x020` 返回 `(0, DECERR)`；写 `0x000`（RO）返回
`SLVERR`。

### D-02 RO 写响应

**决议：**

- `ID`、`STATUS`、`VERSION` 是 RO。任何写操作返回 `SLVERR`，不改变寄存器值。
- 全零 `wstrb` 的 RO 写同样返回 `SLVERR`；响应由地址和访问类型决定，不由
  `wstrb` 或 `wdata` 决定。
- RO 读返回 `OKAY` 和当前值。

**依据：** 冻结设计契约“写 RO 寄存器 -> SLVERR，无副作用”；`spec.md`
`F-023`、`F-025`、`F-047`。

**可观察行为：** `write(0x000, 0xDEADBEEF, 0xF) == SLVERR` 且 `ID` 不变；
`write(0x000, 0, 0x0) == SLVERR` 且 `ID` 不变。

### D-03 W1C 上部 bits 与字节选通

**决议：**

- `IRQ_STATUS[3:0]` 为 W1C。`IRQ_STATUS[31:4]` 是保留位，读为 0，写忽略。
- 只有 `wstrb[0]=1` 才能清除已实现位。`wstrb[3:1]` 对应保留字节，写这些字节
  不改变任何状态位。
- `wdata[i]=1` 清除 bit i；`wdata[i]=0` 保持 bit i；`wstrb[0]=0` 不清除任何位。
- W1C 写不能把任何位从 0 置 1；读 `IRQ_STATUS` 不清除位。
- 同一 `aclk` 沿的上升沿置位优先于 W1C 清除，状态位保持 1。

**依据：** 冻结设计契约的 W1C 和字节选通规则；`spec.md` `F-033`、`F-037`、
`F-038`、`F-039`、`F-048`。

**可观察行为：** 在 `IRQ_STATUS=0b0101` 时写 `0x0000_000F` 且 `wstrb=0x2`，
状态保持 `0b0101`；写 `0x0000_0001` 且 `wstrb=0x1`，bit0 清除，状态变为
`0b0100`；写 `0x0000_0001` 且 `wstrb=0x0`，状态不变。

### D-04 W1C 与同步后的 IRQ 置位同沿

**决议：**

- 若同一 `aclk` 沿既有 2FF 同步后的 `irq_src_i[i]` 0→1 置位事件，又有对
  `IRQ_STATUS[i]` 的 W1C 清除，同步置位优先，`IRQ_STATUS[i]` 在该沿后为 1。
- 该规则只适用于同一 bit；不同 bit 的置位和清除互不影响。
- `model.py` 的 `sample_irq_src()` 建模一个 `aclk` 采样。TB 若要复现“同步置位
  优先”，应在同一建模边沿先调用 `write()` 清除，再调用 `sample_irq_src()`。

**依据：** 粘滞中断的目标是不丢失事件；同步置位优先是 S1 的确定选择。`spec.md`
`F-039`、`F-051`。

**可观察行为：** 在同步后的 bit0 上升沿与 W1C bit0 清除同沿发生时，
`IRQ_STATUS[0]` 在沿后为 1。

### D-05 `irq_src_i` 类型、2FF 与复位 arming

**决议：**

- `irq_src_i[3:0]` 是异步、level-sensitive、高有效输入，没有最小脉宽要求；
  不是 pulse 输入。
- 每个 bit 经过 `irq_src_i -> ff1 -> ff2` 两级 `aclk` 同步器。边沿检测比较
  `ff2` 与上一拍的 `ff2_q`，在 `ff2 & ~ff2_q` 时置位 `IRQ_STATUS`。原始输入和
  `ff1` 不直接参与置位。
- 复位后每个 IRQ bit 独立 unarmed；在全局 2 拍 startup counter 完成后，每个
  bit i 只有在当前 `aclk` 沿的 `ff2[i]` 被观察到低时才置 `armed[i]=1`（不使用
  next-state 值）。复位期间保持高的 bit 只阻止该 bit armed，其他同步为低的 bit
  仍正常 armed。
- 源保持高时 W1C 清除后不会自行重新置位；该 bit 必须先回到低再出现新的同步
  0→1。

**依据：** `task.yaml:constraints.cdc`、`task_brief.md` §5/§7；`spec.md`
`F-041`、`F-042`、`F-045`、`F-051`、`F-053`；假设 `A2`、`A12`、`A15`、`A16`；
`D-23`。

**可观察行为：** 复位释放后 bit3 保持高、bits0-2 为低时，bits0-2 正常 armed 并
响应脉冲，bit3 保持 blocked；bit3 回到低后独立 armed，再拉高经过 2FF + 边沿
检测置位。清除后保持高，状态仍为 0；先低后高才重新置位。

### D-06 `CTRL.ENABLE` 语义

**决议：**

- `CTRL.ENABLE` 是软件可见状态位，只出现在 `STATUS[0]`。
- 它不门控 AXI 访问、寄存器读写、W1C 置位/清除或 `irq_o`。
- `CTRL.ENABLE=0` 时，所有寄存器访问和中断行为与 `CTRL.ENABLE=1` 时相同。

**依据：** 冻结寄存器映射只定义 `STATUS[0]=CTRL.enable`，未定义其他门控；
`spec.md` `F-040`。

**可观察行为：** `CTRL.ENABLE=0` 时写 `SCRATCH` 仍返回 `OKAY` 并更新；中断源
仍能置位 `IRQ_STATUS`，使能后 `irq_o` 仍能拉高。

### D-07 `awprot`/`arprot`

**决议：**

- `awprot[2:0]` 和 `arprot[2:0]` 被忽略。
- 不实现特权、安全或缓存属性检查；不因 PROT 值返回 `SLVERR` 或 `DECERR`。

**依据：** 冻结端口列表包含 PROT，但没有保护检查需求；`spec.md` `F-008`。

**可观察行为：** 遍历 8 个 PROT 值，读写响应和数据与 `PROT=0` 时相同。

### D-08 One outstanding 定义

**决议：**

- 模块最多允许一个写事务和一个读事务同时未完成。
- 写通道和读通道相互独立：写事务未完成时读通道仍可接受 AR；读事务未完成时写
  通道仍可接受 AW/W。
- 同一通道在响应握手完成前不接受第二个请求：写通道在 B 握手前不再接受新的
  AW 或 W；读通道在 R 握手前不再接受新的 AR。
- B 和 R 之间没有顺序保证。

**依据：** `task.yaml` 的“独立 AW/W/B 与 AR/R 通道，单 outstanding”；AXI4-Lite
读写通道独立性；`spec.md` `F-015`、`F-016`。

**可观察行为：** 写事务等待 B 时，`arready` 仍可为 1 并完成读事务；读事务
等待 R 时，`awready`/`wready` 仍可为 1 并完成写事务；同一通道在响应完成前
`ready` 为 0。

### D-09 内部复位 READY 窗口

**决议：**

- 内部复位期间 `awready=0`、`wready=0`、`arready=0`；`bvalid=0`、`rvalid=0`；
  `bresp=0`、`rresp=0`、`rdata=0`；`irq_o=0`。
- `aresetn` 异步拉低内部 `rst_n`；内部 `rst_n` 由 2FF reset synchronizer 在
  `aclk` 上同步释放，释放延迟为 2 个 `aclk` 边沿。
- 内部复位释放后模块进入空闲状态，空闲通道 READY=1，无额外恢复周期。
- 内部复位期间 READY=0，主机不得依赖握手；释放后 READY=1 才接受请求。

**依据：** 2FF reset synchronizer 契约；`spec.md` `F-005`、`F-007`、`F-010`、
`F-052`；`D-22`。

**可观察行为：** 内部复位期间 `awready=wready=arready=0`、
`bvalid=rvalid=0`；内部 `rst_n` 释放后 READY=1，空闲通道可接受请求。

### D-10 2-cycle 响应延迟与副作用时刻

**决议：**

- 写事务的寄存器副作用在 AW 与 W 中较晚的握手沿 T 发生。
- `bvalid` 在 T+2 周期为 1；若 `bready=1`，该周期完成 B 握手；下一写请求不早于
  T+3 接受。
- 读地址在 AR 握手沿 T 采样；读数据在 T+1 采样；`rvalid` 在 T+2 周期为 1；若
  `rready=1`，该周期完成 R 握手；下一读请求不早于 T+3 接受。
- 固定 2-cycle 响应，约 3 cycles/事务/通道；不增加额外等待状态。
- 写事务使用 AW 握手沿采样的地址和 W 握手沿采样的数据/字节选通。
- 内部复位期间不产生 B/R 响应；内部复位释放后才接受并响应请求。

**依据：** `task.yaml:constraints.timing`、`task_brief.md` §5/§7；`spec.md`
`F-017`、`F-052`、`F-055`、`F-056`、`F-057`；`D-22`、`D-27`、`D-28`。

**可观察行为：** AW+W 同沿握手 T 后，T+2 `bvalid=1`；AR 握手 T 后，T+1 采样
读数据，T+2 `rvalid=1` 且 `rdata` 正确；每通道约 3 周期/事务；内部复位期间无响应。

### D-11 read-after-write at the AR edge

**决议：**

- 读事务的 AR 握手沿为 T，读数据在 T+1 采样。
- 写副作用在 T 发生时，对 AR 在 T、数据在 T+1 采样的读可见（read-after-write at
  the AR edge）。
- 写副作用在 T+1 发生时，对该读不可见；T+1 是读数据采样沿，读返回 pre-edge
  旧值。
- W1C 清除或同步 IRQ 置位在 T 时对该读可见；在 T+1 时不可见。
- `model.py` 不直接建模周期；TB 若要复现 read-after-write，应在同一建模边沿先
  调用 `write()`，再调用 `read()`；若要建模 T 读后接 T+1 写，应先调用 `read()`，
  再调用 `write()`。

**依据：** `task.yaml:constraints.timing`、`task_brief.md` §5/§7；`spec.md`
`F-018`；`D-27`。

**可观察行为：** 同沿 T 先 `write(SCRATCH)` 再 `read(SCRATCH)` 返回 T 的新值；
先 `read(SCRATCH)` 再执行 T+1 `write` 返回 pre-edge 旧值。`STATUS`/`IRQ_STATUS`
同理：T 的更新可见，T+1 的更新为 pre-edge。

### D-12 内部复位期间事务

**决议：**

- `aresetn` 在事务处理中置低时，内部 `rst_n` 异步复位；模块放弃该事务。
- 不产生 B 或 R 响应；部分 AW/W/AR 握手状态被丢弃。
- 已经发生的寄存器副作用被复位值覆盖。
- IRQ 2FF synchronizer、`ff2_q`、`arm_count`、`armed[]` 同时复位。
- 内部复位期间 READY=0；主机在内部 `rst_n` 释放后重新发起事务。

**依据：** 异步复位和 2FF 同步释放契约；`spec.md` `F-006`、`F-047`、`F-052`；
`D-22`。

**可观察行为：** 写事务中途复位，无 `bvalid`；内部复位期间 READY=0；内部
`rst_n` 释放后读寄存器为复位值，主机重试写成功。

### D-13 保留位与保留地址

**决议：**

- `CTRL[31:1]`、`STATUS[31:2]`、`IRQ_STATUS[31:4]`、`IRQ_ENABLE[31:4]` 为
  保留位；读为 0，写忽略，软件不能置 1。
- 未映射地址和非对齐地址返回 `DECERR`；读数据 0，写无副作用。
- 不做地址别名。

**依据：** 冻结寄存器映射；`spec.md` `F-020`、`F-022`、`F-031`、`F-033`、
`F-034`、`F-049`。

**可观察行为：** 写 `CTRL=0xFFFF_FFFF` 后读回 `0x0000_0001`；写
`IRQ_ENABLE=0xFFFF_FFFF` 后读回 `0x0000_000F`；读 `0x020` 返回
`(0, DECERR)`。

### D-14 全零 `wstrb` 写

**决议：**

- 对映射 RW 或 W1C 寄存器，`wstrb=0x0` 的写返回 `OKAY`，但不改变任何状态。
- 对映射 RO 寄存器，`wstrb=0x0` 的写返回 `SLVERR`，不改变任何状态。
- 对非对齐或未映射地址，`wstrb=0x0` 的写返回 `DECERR`。

**依据：** 响应由地址和访问类型决定；`spec.md` `F-023`、`F-024`、`F-036`。

**可观察行为：** `write(0x004, 0xFFFF_FFFF, 0x0) == OKAY` 且 `SCRATCH` 不变；
`write(0x000, 0, 0x0) == SLVERR` 且 `ID` 不变。

### D-15 读 `IRQ_STATUS` 与 W1C 方向

**决议：**

- 读 `IRQ_STATUS` 返回当前粘滞位，不清除任何位。
- W1C 写只能清除，不能置位。
- 读任何寄存器都没有副作用。

**依据：** 冻结 W1C 语义；`spec.md` `F-033`、`F-035`、`F-038`、`F-048`。

**可观察行为：** 连续读 `IRQ_STATUS` 两次返回值相同；W1C 写 `0x0` 后状态不变；
W1C 写 `0x1` 只清除 bit0，不能把 bit0 从 0 置 1。

### D-16 `STATUS[1]` 与 `irq_o`

**决议：**

- `STATUS[1]` 是当前组合 `irq_o`，不是粘滞副本。
- `irq_o = |(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])`。
- `STATUS` 数据在 AR 后 T+1 采样，`rvalid` 在 T+2；`STATUS[1]` 反映 T+1
  采样的 `irq_o`。
- 更新 `IRQ_STATUS` 或 `IRQ_ENABLE` 的 `aclk` 沿之后，组合 `irq_o` 在同一周期
  反映新值；TB 在沿后采样。T 的更新对 `STATUS` 读可见（read-after-write at the
  AR edge）；T+1 的更新为 pre-edge 旧值。
- `irq_o` 是组合输出，不是寄存器输出，不做毛刺过滤。

**依据：** 冻结寄存器映射 `STATUS` bit1=`irq_o`；冻结中断公式；`spec.md`
`F-032`、`F-043`、`F-044`。

**可观察行为：** `IRQ_STATUS=0xF`、`IRQ_ENABLE=0x1` 时 `irq_o=1` 且
`STATUS` 读回 bit1=1；`IRQ_ENABLE=0x0` 时 `irq_o=0` 且 `STATUS` bit1=0。

### D-17 `ID`/`VERSION` 常量

**决议：**

- `ID=0x4158_494C`，`VERSION=0x0001_0000`。
- 两者都是 RO；写返回 `SLVERR`，值不变。
- 常量不因读地址、复位次数或相邻寄存器访问而改变。

**依据：** 冻结寄存器映射和 G1 修订常量；`spec.md` `F-028`、`F-029`；`D-25`。

**可观察行为：** 读 `0x000` 恒为 `0x4158_494C`；读 `0x01C` 恒为
`0x0001_0000`；写后读值不变。

### D-18 复位 arming 与高穿复位

**决议：**

- 复位后每个 IRQ bit 独立 unarmed；`sync_ff1=sync_ff2=sync_q=0`，`arm_count=0`，
  `armed=[False, False, False, False]`。
- 复位期间或复位释放后某 bit 保持高只阻止该 bit，其他同步为低的 bit 仍正常
  armed；该 bit 不置位 `IRQ_STATUS`。
- 全局 2 拍 startup counter 完成后，每个 bit 只有在当前 `aclk` 沿的 `ff2[i]`
  为低时才置 `armed[i]=1`（非 next-state）；复位释放时为低的 bit 按正常 2FF
  延迟独立 armed。
- 高电平 bit 必须先低后高，才能产生新的同步 0→1 并置位。
- 源保持高时 W1C 清除后不会自行重新置位。

**依据：** `task_brief.md` §5/§7；`spec.md` `F-045`、`F-053`；`D-23`。

**可观察行为：** 复位释放后 bit3 保持高、bits0-2 为低时，bits0-2 正常 armed 并
响应脉冲，bit3 保持 unarmed；bit3 回到低后独立 armed，再拉高经过 2FF + 边沿
检测置位。

### D-19 错误响应与中断隔离

**决议：**

- `DECERR` 和 `SLVERR` 只影响对应事务的响应，不改变 `IRQ_STATUS`、
  `IRQ_ENABLE` 或 `irq_o`。
- 错误响应不设置任何中断标志；中断块只跟踪 2FF 同步后的 `irq_src_i` 0→1。

**依据：** 冻结中断源定义；`spec.md` `F-047`。

**可观察行为：** 在 `IRQ_STATUS=0`、`IRQ_ENABLE=0xF` 时执行未映射读/写，返回
`DECERR`，`IRQ_STATUS` 和 `irq_o` 保持 0。

### D-20 单时钟与受控 CDC

**决议：**

- 模块只使用 `aclk`。
- 只允许两条 2FF CDC 路径：`irq_src_i` 同步器和复位释放同步器。
- 没有其他 CDC、异步 FIFO、同步器或第二个时钟。
- `irq_src_i` 是异步输入，不是 `aclk` 同步信号。

**依据：** `task.yaml:constraints.cdc`；`spec.md` `F-002`、`F-009`、`F-050`；
`D-21`、`D-22`。

**可观察行为：** 结构检查只有一个时钟端口；只存在两条 2FF 同步路径；综合/形式
检查无其他 CDC 单元。

### D-21 IRQ 2FF + 第二级边沿检测

**决议：**

- 每个 `irq_src_i[i]` 经过 `irq_src_i -> ff1 -> ff2` 两级 `aclk` 同步器。
- 边沿检测比较 `ff2` 与上一拍的 `ff2_q`，在 `ff2 & ~ff2_q` 时置位
  `IRQ_STATUS[i]`。
- 原始 `irq_src_i` 和 `ff1` 不直接参与置位。
- `ff2` 在输入高后 2 个 `aclk` 采样变高；下一次 `ff2`/`ff2_q` 比较产生置位。
  已 armed 时 raw high 到 status set 约为 2-3 个 `aclk` 周期；这是 IRQ 同步延迟。

**依据：** `task.yaml:constraints.cdc`、`task_brief.md` §5；`spec.md`
`F-041`、`F-051`；`D-05`。

**可观察行为：** 输入低后拉高，`IRQ_STATUS` 在 2FF + 边沿检测后置位；高电平
保持不会重复置位；原始输入或 `ff1` 的直接跳变不会置位。

### D-22 2FF reset synchronizer 与 READY 窗口

**决议：**

- `aresetn` 异步拉低内部 `rst_n`；内部 `rst_n` 由 2FF reset synchronizer 在
  `aclk` 上同步释放，释放延迟为 2 个 `aclk` 边沿。
- 内部复位期间 `awready=wready=arready=0`、`bvalid=rvalid=0`、
  `bresp=rresp=2'b00`、`rdata=0x0000_0000`、`irq_o=0`。
- 内部复位释放后，空闲通道 READY=1。
- 事务在 `aresetn` 置低时中止，不产生 B/R 响应；主机在内部复位释放后重试。

**依据：** `task.yaml:constraints.cdc`、`task_brief.md` §5；`spec.md`
`F-003`、`F-005`、`F-006`、`F-052`；`D-09`、`D-12`。

**可观察行为：** 内部复位期间 READY=0 且无响应；内部 `rst_n` 释放后 READY=1；
事务中途复位无 B/R，重试成功。

### D-23 per-bit armed/startup

**决议：**

- 复位后每个 IRQ bit 独立 unarmed；`sync_ff1=sync_ff2=sync_q=0`，
  `arm_count=0`，`armed=[False, False, False, False]`。
- `arm_count` 是全局 2 拍 startup counter，不是 per-bit counter。内部复位释放后
  从 0 开始；前两个 `aclk` 沿只递增 `arm_count`；从第三个 `aclk` 沿起，每个
  current `ff2[i]` 为低的 bit 置 `armed[i]=True`。
- arming 评估当前 `ff2`，不使用 next-state 值；某 bit 保持高不会阻止其他 bit
  armed。某 bit 在第三个沿仍为高则保持 unarmed，直到后续某个沿 current `ff2`
  为低。
- 复位期间保持高电平的 bit 被忽略；该 bit 必须先低后高。
- 复位释放时为低的 bit 按正常 2FF 延迟独立 armed。
- 一旦某 bit armed，在复位前保持 armed。

**依据：** `task_brief.md` §5/§7；`spec.md` `F-053`；`D-18`。

**可观察行为：** bit3 高穿复位、bits0-2 为低时，bits0-2 armed 并响应脉冲，
bit3 保持 blocked；bit3 回到低后独立 armed，再拉高产生置位。一个 bit 未 armed
不影响其他 bit。

### D-24 Level-sensitive vs pulse

**决议：**

- `irq_src_i` 是 level-sensitive、高有效输入；高电平表示中断请求 pending。
- 没有最小脉宽要求；不是 pulse 输入。
- 软件通过 W1C 清除 `IRQ_STATUS`；源保持高时清除后不会自行重新置位。
- 2FF + 边沿检测仍将同步后的 0→1 转换为粘滞置位。

**依据：** `task.yaml:scope.in_scope`、`task_brief.md` §5/§7；`spec.md`
`F-045`、`F-053`；`D-05`、`D-18`。

**可观察行为：** 源保持高只置位一次；W1C 清除后保持高不重设；先低后高再置位。

### D-25 新常量

**决议：**

- `ID=0x4158_494C`；`VERSION=0x0001_0000`。
- 两者都是 RO；写返回 `SLVERR`，值不变。

**依据：** `task.yaml:brief`、`task_brief.md` §7；`spec.md` `F-004`、`F-028`、
`F-029`；`D-17`。

**可观察行为：** 读 `0x000` 返回 `0x4158_494C`；读 `0x01C` 返回
`0x0001_0000`；写后不变。

### D-26 屏蔽状态仍置位

**决议：**

- `IRQ_ENABLE[i]=0` 不阻止 `IRQ_STATUS[i]` 置位；使能位只屏蔽 `irq_o`。
- `IRQ_STATUS` 的 sticky 行为、W1C 清除和读取与使能位无关。
- `IRQ_ENABLE` 更新后的 `irq_o` 观察点遵循 `D-16`：沿后立即反映新值，TB 在沿后
  采样；`STATUS` 数据在 T+1 采样，T 的更新可见，T+1 的更新为 pre-edge。

**依据：** `task_brief.md` §7；`spec.md` `F-044`、`F-054`。

**可观察行为：** 屏蔽时同步置位仍使 `IRQ_STATUS[i]=1`，`irq_o=0`；使能后
`irq_o=1`；再次屏蔽后状态位仍为 1。

### D-27 2-cycle 流水线阶段

**决议：**

- 写流水线：AW/W 中较晚握手沿 T → 寄存器副作用 T → `bvalid` T+2 → 若
  `bready=1`，B 握手 T+2 → 下一写请求不早于 T+3。
- 读流水线：AR 握手沿 T → 读数据采样 T+1 → `rvalid` T+2 → 若 `rready=1`，
  R 握手 T+2 → 下一读请求不早于 T+3。
- `bresp` 在 `bvalid=1` 期间稳定；`rdata`/`rresp` 在 `rvalid=1` 期间稳定。
- 内部复位清除写响应/读数据流水线寄存器，不产生 B/R 响应。

**依据：** `task.yaml:constraints.timing`、`task_brief.md` §5/§7；`spec.md`
`F-055`、`F-056`；`D-10`。

**可观察行为：** 写请求 T 后 T+2 才看到 `bvalid`；读请求 T 后 T+1 采样数据、
T+2 才看到 `rvalid`；READY=1 时下一请求 T+3 可接受。

### D-28 Throughput / outstanding

**决议：**

- 模块支持 1 个写事务和 1 个读事务同时未完成；同通道最多 1 个。
- `bready=1`/`rready=1` 时，每通道约 3 个 `aclk` 周期完成一个事务；合计峰值约
  2 个事务/3 个 `aclk` 周期。
- 不增加额外等待状态；B 和 R 之间没有顺序保证。

**依据：** `task.yaml:constraints.timing`、`task_brief.md` §7；`spec.md`
`F-015`、`F-057`。

**可观察行为：** 背靠背写/读在 T+2 完成响应、T+3 接受下一请求；读和写可并发。

---

## 3. 未决项

无。所有影响接口、寄存器映射、响应策略和中断语义的决策都已在本文件中记录。
没有需要人类在 G1 前裁决的开放问题。

## 4. 变更规则

- 接口信号、地址映射、寄存器字段、错误响应策略或中断语义的变更必须回到 G1。
- 微架构实现方式（状态机编码、寄存器实现、组合/时序划分）不属于 S1 契约，
  由 S2/S3 在 G1 冻结的接口内决定。
- 验证计划必须从 `F-001` 到 `F-057` 派生，不得从 RTL 实现反向派生。
