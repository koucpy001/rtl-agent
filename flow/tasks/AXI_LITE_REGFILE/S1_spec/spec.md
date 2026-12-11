# 规格说明：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S1_spec` |
| Gate | `G1` |
| Owner | `spec-modeler` |
| Status | Ready for G1 review |
| Spec version | 2 |
| Inputs | `flow/tasks/AXI_LITE_REGFILE/task.yaml`、`flow/tasks/AXI_LITE_REGFILE/S0_intake/task_brief.md`、`flow/tasks/AXI_LITE_REGFILE/S0_intake/manifest.yaml` |
| Companion artifacts | `regmap.yaml`、`model.py`、`open_questions.md`、`grill.md` |

本文档是 G1 契约。功能需求 ID（`F-xxx`）稳定不变，验证计划只能引用这些 ID。
G1 之后任何接口信号或寄存器映射变更都必须重新走 G1 审核。

---

## 1. 目的与范围

`AXI_LITE_REGFILE` 是一个可综合的 AXI4-Lite 从端寄存器文件，作为 v0.2 工作流的
独立验证样本。软件通过 32 位 AXI4-Lite 访问 8 个 32 位寄存器，完成标识读取、
scratch 数据存取、使能状态观察、4 位 level-sensitive 粘滞中断状态管理以及中断
使能控制。模块输出一个组合中断 `irq_o`。

模块只有 `aclk` 一个时钟域。`aresetn` 低有效，异步置位；内部 2FF reset
synchronizer 在 `aclk` 上同步释放内部 `rst_n`。`irq_src_i[3:0]` 是唯一异步数据
输入，经过 2FF synchronizer 后使用。除 `irq_src_i` 和复位释放这两条 2FF 路径
外，没有其他 CDC。

### 1.1 In scope

- AXI4-Lite 从端，32 位数据，12 位字节地址（4 KB 空间）。
- 8 个 32 位寄存器：3 个 RO、4 个 RW、1 个 W1C。
- AW/W/B 与 AR/R 独立通道；1 写 + 1 读可并发，同通道 1 outstanding。
- Level-sensitive 4 位中断源 `irq_src_i`、2FF synchronizer、复位后每 bit arming、
  使能掩码、W1C 清除、组合 `irq_o`。
- 内部 2FF reset synchronizer：`aresetn` 异步置位、内部 `rst_n` 同步释放。
- 字节选通、非对齐/未映射地址错误响应、RO 写 `SLVERR`。
- 固定 2-cycle 读写响应；read-after-write at the AR edge；每通道约 3 cycles/事务。
- 复位值、通道稳定性、无组合 VALID/READY 依赖。
- 单 `aclk` 时钟域；除 `irq_src_i` 和复位释放两条 2FF 路径外无 CDC。

### 1.2 Out of scope

- AXI4 突发、ID、QoS、Region、多 outstanding。
- 多时钟设计；除 `irq_src_i` 和复位释放两个 2FF synchronizer 之外的 CDC。
- AXI clock converter、异步桥、异步 FIFO、低功耗、DFT、STA、门控时钟。
- 软件驱动、总线矩阵、DMA。
- AXI 保护属性（特权/安全）检查。

---

## 2. 接口契约

### 2.1 信号表

- AXI4-Lite 同步输入（`aw*`、`w*`、`bready`、`ar*`、`rready`）在 `aclk` 上升沿
  采样。
- `irq_src_i` 是异步输入，只在 2FF synchronizer 之后使用。
- `aresetn` 是异步复位；内部 `rst_n` 由 2FF reset synchronizer 同步释放。
- 除 `irq_o` 外，输出都是 `aclk` 同步输出；`irq_o` 是由 `aclk` 域寄存器组合
  产生的输出。

| 信号 | 方向 | 位宽 | 时钟/复位域 | 复位值 | 说明 |
|---|---:|---:|---|---|---|
| `aclk` | input | 1 | Clock | N/A | 唯一时钟。 |
| `aresetn` | input | 1 | 异步置位；内部 2FF reset synchronizer 同步释放 | N/A | 低有效复位。`aresetn=0` 异步拉低内部 `rst_n`。 |
| `awaddr` | input | 12 | `aclk` | N/A | 写地址，字节地址。 |
| `awprot` | input | 3 | `aclk` | N/A | 写保护属性，忽略。 |
| `awvalid` | input | 1 | `aclk` | N/A | 写地址有效。 |
| `awready` | output | 1 | `aclk` | `0`（内部复位期间；释放后空闲为 `1`） | 写地址就绪。 |
| `wdata` | input | 32 | `aclk` | N/A | 写数据。 |
| `wstrb` | input | 4 | `aclk` | N/A | 写字节选通，每字节一位。 |
| `wvalid` | input | 1 | `aclk` | N/A | 写数据有效。 |
| `wready` | output | 1 | `aclk` | `0`（内部复位期间；释放后空闲为 `1`） | 写数据就绪。 |
| `bresp` | output | 2 | `aclk` | `2'b00` | 写响应；仅在 `bvalid=1` 时有效。 |
| `bvalid` | output | 1 | `aclk` | `0` | 写响应有效。 |
| `bready` | input | 1 | `aclk` | N/A | 写响应就绪。 |
| `araddr` | input | 12 | `aclk` | N/A | 读地址，字节地址。 |
| `arprot` | input | 3 | `aclk` | N/A | 读保护属性，忽略。 |
| `arvalid` | input | 1 | `aclk` | N/A | 读地址有效。 |
| `arready` | output | 1 | `aclk` | `0`（内部复位期间；释放后空闲为 `1`） | 读地址就绪。 |
| `rdata` | output | 32 | `aclk` | `0x0000_0000` | 读数据；仅在 `rvalid=1` 时有效。 |
| `rresp` | output | 2 | `aclk` | `2'b00` | 读响应；仅在 `rvalid=1` 时有效。 |
| `rvalid` | output | 1 | `aclk` | `0` | 读响应有效。 |
| `rready` | input | 1 | `aclk` | N/A | 读响应就绪。 |
| `irq_src_i` | input | 4 | 异步数据输入；2FF synchronizer 到 `aclk` | N/A | 4 位 level-sensitive 中断源，高有效；无最小脉宽要求。 |
| `irq_o` | output | 1 | 组合，源自 `aclk` 状态 | `0` | 中断输出，高有效；`irq_o = |(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])`。 |

内部复位期间（`aresetn=0` 或内部 `rst_n=0`）`awready=wready=arready=0`；内部
`rst_n` 同步释放后，空闲通道的 READY 为 1。`irq_src_i` 是异步输入，不能当作
`aclk` 同步信号直接使用。

`bresp`、`rresp`、`rdata` 只在对应 VALID 为 1 时构成有效载荷。VALID 为 0 时载荷
不参与协议检查。

### 2.2 AXI4-Lite 协议规则

1. 模块只实现 AXI4-Lite。没有 `awid`、`wid`、`bid`、`arid`、`rid`、`awlen`、
   `awsize`、`awburst`、`arlen`、`arsize`、`arburst`、`awqos`、`arqos`、
   `awregion`、`arregion` 端口。
2. 写通道和读通道相互独立。模块最多允许一个写事务和一个读事务同时未完成；同一
   通道不得有第二个未完成事务。
3. 内部复位释放后，空闲时 `awready`、`wready`、`arready` 为 1；内部复位期间
   READY 为 0。READY 不得组合依赖对应 VALID；READY 一旦为 1，应在握手完成前
   保持为 1，内部复位可以覆盖该规则。
4. AW 和 W 可以任意顺序到达，间隔任意多个 `aclk` 周期。`bvalid` 只能在同一次写
   事务的 AW 和 W 都握手后置位。
5. `bvalid` 不得组合依赖 `bready`。`bvalid` 一旦为 1，应保持到 `bready` 握手，
   期间 `bresp` 稳定。
6. AR 握手沿为 T；读数据在 T+1 采样，`rvalid` 在 T+2 周期置位。`rvalid` 不得
   组合依赖 `rready`。`rvalid` 一旦为 1，应保持到 `rready` 握手，期间 `rdata`、
   `rresp` 稳定。
7. 每个被接受的写事务只产生一个 B 响应；每个被接受的读事务只产生一个 R 响应。
   B 和 R 之间没有顺序保证。
8. 写事务的寄存器副作用在 AW 与 W 中较晚的握手沿 T 发生；`bvalid` 在 T+2 周期
   为 1。读数据在 AR 沿 T 之后的 T+1 采样；`rvalid` 在 T+2 周期为 1。模块不增加
   额外等待状态。
9. 同沿读写采用 read-after-write at the AR edge：T 的写副作用、W1C 清除或同步
   IRQ 置位对 AR 在 T、数据在 T+1 采样的读可见；T+1 的写副作用、W1C 清除或同步
   IRQ 置位与读数据采样同沿发生，读返回 pre-edge 旧值。
10. `aresetn` 异步置低内部 `rst_n`；内部 `rst_n` 经 2FF reset synchronizer 在
    `aclk` 上同步释放。内部复位期间 `bvalid=0`、`rvalid=0`、READY=0、响应载荷
    为 0、`irq_o=0`；复位中止任何未完成事务，不产生响应。主机在内部复位释放后
    重新发起事务。
11. `irq_src_i` 是异步、level-sensitive、高有效输入，没有最小脉宽要求。模块用
    `irq_src_i -> ff1 -> ff2` 的 2FF synchronizer 将其同步到 `aclk`，并在 `ff2`
    相对 `ff2_q` 的 0→1 上置位 `IRQ_STATUS`。复位后每个 bit 独立 arming：只有
    该 bit 的同步输入被观察到低时才 armed；某个 bit 在复位期间保持高只阻止该
    bit，其他低电平 bit 仍可正常 armed。高电平 bit 必须先回到低再出现新的 0→1
    才能置位。
12. 除 `irq_src_i` 的 2FF synchronizer 和内部复位释放的 2FF synchronizer 外，
    模块不得包含其他 CDC、同步器或异步 FIFO。

### 2.3 模块绝对不能发生的行为

- 不得在 AW/W 未全部握手时给出 B 响应，或不得在 AR 未握手时给出 R 响应。
- 不得在 `bvalid=1 && bready=0` 时改变 `bresp`，不得在
  `rvalid=1 && rready=0` 时改变 `rdata`、`rresp`。
- 不得对同一请求给出多个响应，不得给出无请求的响应。
- 不得让 READY 组合依赖 VALID，不得让 `bvalid`/`rvalid` 组合依赖
  `bready`/`rready`。
- 不得在读、错误响应、非对齐或未映射访问上改变寄存器状态。
- 不得通过 W1C 写把 `IRQ_STATUS` 置 1，不得在读 `IRQ_STATUS` 时清除位。
- 不得把未映射地址别名到已映射寄存器，不得对未映射或非对齐访问返回 `OKAY`。
- 不得使用 `aclk` 之外的时钟；不得引入除 `irq_src_i` 2FF 和复位释放 2FF 之外的
  CDC、同步器或异步 FIFO。
- 不得把复位期间保持高电平的 `irq_src_i` 当作有效中断；某个 bit 未 armed 前不得
  置位对应的 `IRQ_STATUS` bit。一个 bit 未 armed 不得阻止其他 bit 正常 armed 和
  置位。
- 不得把 `irq_src_i` 当作同步信号或要求最小脉宽。

---

## 3. 寄存器映射

权威寄存器映射是 `regmap.yaml`。摘要如下：

| Offset | Name | Access | Reset | 用途 |
|---:|---|---|---:|---|
| `0x000` | `ID` | RO | `0x4158_494C` | 模块标识常量。 |
| `0x004` | `SCRATCH` | RW | `0x0000_0000` | 通用 scratch 数据。 |
| `0x008` | `CTRL` | RW | `0x0000_0000` | bit0 `ENABLE`；其余保留。 |
| `0x00C` | `STATUS` | RO | `0x0000_0000` | bit0=`CTRL.ENABLE`，bit1=`irq_o`。 |
| `0x010` | `IRQ_STATUS` | W1C | `0x0000_0000` | 4 位 level-sensitive 粘滞中断状态。 |
| `0x014` | `IRQ_ENABLE` | RW | `0x0000_0000` | 4 位中断使能。 |
| `0x018` | `SCRATCH2` | RW | `0x0000_0000` | 第二个通用 scratch 数据。 |
| `0x01C` | `VERSION` | RO | `0x0001_0000` | 版本常量。 |

### 3.1 地址解码

- 地址是 12 位字节地址，空间为 `0x000` 到 `0xFFF`。
- 只有低两位为 `2'b00` 且偏移属于
  `0x000`、`0x004`、`0x008`、`0x00C`、`0x010`、`0x014`、`0x018`、`0x01C`
  的访问是映射访问。
- 非对齐地址（`addr[1:0] != 2'b00`）返回 `DECERR`。
- 未映射的对齐地址返回 `DECERR`。
- 读错误时 `rdata=0x0000_0000`；写错误时无寄存器副作用。
- 不做地址别名。`0x020` 到 `0xFFF` 的对齐地址全部未映射。
- 地址解码错误优先于只读写错误：非对齐或未映射地址即使落在只读寄存器范围，也
  返回 `DECERR`。

### 3.2 访问规则

- **RW**：读返回当前值，写按 `wstrb` 更新。
- **RO**：读返回当前值；写返回 `SLVERR`，无副作用。
- **W1C**：读返回当前粘滞位；写 1 清除选中位，写 0 保持；写不能置位。
- **保留位**：读为 0，写忽略；保留位不能被软件置 1。
- **保留地址**：返回 `DECERR`，读数据为 0，写无副作用。
- **读副作用**：无。读任何寄存器都不改变状态、粘滞位、使能位或 `irq_o`。
- **字节选通**：写数据按 `wstrb` 逐字节应用。未选中的字节保持不变。
- **全零 `wstrb`**：对映射的 RW/W1C 写返回 `OKAY`，无状态变化；对映射的 RO 写
  返回 `SLVERR`，无状态变化。
- **错误响应不影响中断**：`DECERR`、`SLVERR` 不改变 `IRQ_STATUS`、
  `IRQ_ENABLE` 或 `irq_o`。

---

## 4. 功能需求

需求文本使用“应”表示必须实现，“不得”表示禁止行为。每条需求都可测试，并在
第 9 节给出来源和可观察行为。

### 4.1 接口、时钟与复位

- **F-001**：模块应实现 AXI4-Lite 从端接口，端口集合与位宽为：`aclk`、
  `aresetn`、`awaddr[11:0]`、`awprot[2:0]`、`awvalid`、`awready`、
  `wdata[31:0]`、`wstrb[3:0]`、`wvalid`、`wready`、`bresp[1:0]`、`bvalid`、
  `bready`、`araddr[11:0]`、`arprot[2:0]`、`arvalid`、`arready`、`rdata[31:0]`、
  `rresp[1:0]`、`rvalid`、`rready`、`irq_src_i[3:0]`、`irq_o`。模块不得增加
  AXI ID、突发长度、QoS、Region 或写应答依赖信号。
- **F-002**：模块应只使用 `aclk` 一个时钟；所有寄存器、粘滞位、同步器状态、
  边沿检测状态和 AXI 响应状态应在 `aclk` 上升沿更新。模块不得包含第二个时钟；
  除 `irq_src_i` 的 2FF synchronizer 和复位释放的 2FF synchronizer 外，不得包含
  其他 CDC。
- **F-003**：`aresetn` 应为低有效复位，异步置位内部 `rst_n`；内部 `rst_n` 应由
  2FF reset synchronizer 在 `aclk` 上同步释放，释放延迟为 2 个 `aclk` 边沿。
  `aresetn` 为低时，模块应异步复位所有寄存器、同步器状态和输出，且不要求
  `aclk` 翻转。
- **F-004**：复位后寄存器值应为：`ID=0x4158_494C`、`VERSION=0x0001_0000`、
  `SCRATCH=0x0000_0000`、`SCRATCH2=0x0000_0000`、`CTRL=0x0000_0000`、
  `STATUS=0x0000_0000`、`IRQ_STATUS=0x0000_0000`、
  `IRQ_ENABLE=0x0000_0000`。
- **F-005**：内部复位期间 AXI 输出应为：`awready=0`、`wready=0`、`arready=0`、
  `bvalid=0`、`rvalid=0`、`bresp=2'b00`、`rresp=2'b00`、
  `rdata=0x0000_0000`；`irq_o=0`。内部复位释放后，空闲通道的 READY 应为 1。
- **F-006**：若 `aresetn` 在事务处理中置低，模块应放弃该事务：不产生 B 或 R
  响应，不保留部分 AW/W/AR 状态；已经发生的寄存器副作用被复位值覆盖。复位同时
  清除 IRQ synchronizer、边沿检测和 arming 状态。主机应在内部复位释放后重新发起
  事务。
- **F-007**：内部 `rst_n` 释放后，模块应处于空闲状态；`awready`、`wready`、
  `arready` 应为 1，`bvalid`、`rvalid` 应为 0。模块不得在内部复位释放后产生
  未经请求的响应。
- **F-008**：`awprot[2:0]` 和 `arprot[2:0]` 应被忽略；模块不得因保护属性产生
  `SLVERR` 或 `DECERR`，也不得实现特权或安全访问检查。
- **F-009**：模块不得使用 `aclk` 之外的任何时钟，不得包含异步 FIFO；只允许
  `irq_src_i` 的 2FF synchronizer 和复位释放的 2FF synchronizer 两条 CDC 路径，
  不得增加其他跨时钟域路径。`irq_src_i` 是异步输入，不是 `aclk` 同步信号。

### 4.2 AXI 通道行为

- **F-010**：内部复位释放后，`awready`、`wready`、`arready` 在对应通道空闲时应
  为 1，且不得组合依赖 `awvalid`、`wvalid`、`arvalid`。内部复位期间 READY 应为
  0。READY 一旦为 1，应在对应 VALID 握手完成前保持为 1；内部复位可以覆盖该
  规则。
- **F-011**：`bvalid` 不得组合依赖 `bready`。`bvalid` 一旦为 1，应在 `bready`
  握手完成前保持为 1，`bresp` 在该期间应保持不变。
- **F-012**：`rvalid` 不得组合依赖 `rready`。`rvalid` 一旦为 1，应在 `rready`
  握手完成前保持为 1，`rdata` 和 `rresp` 在该期间应保持不变。
- **F-013**：模块不得在 AW 和 W 都完成握手之前置 `bvalid=1`；不得在 AR 完成
  握手之前置 `rvalid=1`。`bvalid` 只能在对应写事务的 AW 和 W 均握手后置位；
  `rvalid` 只能在对应读事务的 AR 握手后置位。
- **F-014**：每个被接受的写事务应只产生一个 B 响应；每个被接受的读事务应只产生
  一个 R 响应。模块不得产生没有对应请求的响应，也不得对同一请求重复响应。
- **F-015**：模块最多允许一个写事务和一个读事务同时处于未完成状态；写通道和读
  通道相互独立。模块不得在某个通道的响应完成前接受该通道的第二个请求。
- **F-016**：AW 和 W 可以任意顺序到达，间隔任意多个 `aclk` 周期；模块应将同一次
  写事务的 AW 与 W 配对。AR 与写事务相互独立，读写可以同时处于未完成状态。B 和
  R 之间没有顺序保证。
- **F-017**：定义握手沿 T。写事务的寄存器副作用应在 AW 与 W 中较晚的握手沿
  T 发生；`bvalid` 应在 T+2 周期为 1，`bresp` 在 `bvalid=1` 期间保持稳定，直到
  `bready`。读事务的 AR 握手沿为 T；读数据应在 T+1 采样，`rvalid` 应在 T+2
  周期为 1，`rdata`/`rresp` 在 `rvalid=1` 期间保持稳定，直到 `rready`。模块不得
  增加额外等待状态。写事务使用 AW 握手沿采样的地址和 W 握手沿采样的数据与字节
  选通。
- **F-018**：同沿读写采用 read-after-write at the AR edge。写副作用在 T 发生时，
  对 AR 在 T、数据在 T+1 采样的读可见；写副作用在 T+1 发生时，对该读不可见：
  T+1 是读数据采样沿，读返回 pre-edge 旧值。W1C 清除或 IRQ 置位在 T 时对该读
  可见；在 T+1 时不可见。
- **F-019**：`bresp` 仅在 `bvalid=1` 时有效；`rresp` 和 `rdata` 仅在 `rvalid=1`
  时有效。`bvalid=0` 或 `rvalid=0` 时，对应载荷不构成有效响应。

### 4.3 地址解码与响应

- **F-020**：模块应把 `awaddr[11:0]` 和 `araddr[11:0]` 解释为字节地址；只有低
  两位为 `2'b00` 且落在 `0x000`、`0x004`、`0x008`、`0x00C`、`0x010`、
  `0x014`、`0x018`、`0x01C` 的访问才是映射访问。模块不得对地址做别名映射。
- **F-021**：非对齐读或写（`addr[1:0] != 2'b00`）应返回 `DECERR`；读操作的
  `rdata` 应为 `0x0000_0000`；写操作不得改变任何寄存器。
- **F-022**：未映射的对齐读或写应返回 `DECERR`；读操作的 `rdata` 应为
  `0x0000_0000`；写操作不得改变任何寄存器。
- **F-023**：对映射的只读寄存器 `ID`、`STATUS`、`VERSION` 的写操作应返回
  `SLVERR`，且不得改变任何寄存器。
- **F-024**：对映射的 `SCRATCH`、`SCRATCH2`、`CTRL`、`IRQ_ENABLE`、
  `IRQ_STATUS` 的写操作应返回 `OKAY`；写副作用按第 4.4 节执行。
- **F-025**：对映射寄存器的读操作应返回 `OKAY`，并返回第 4.4 节定义的数据；
  模块不得对映射读返回 `SLVERR`。
- **F-026**：响应编码应为 `OKAY=2'b00`、`SLVERR=2'b10`、`DECERR=2'b11`；
  模块不得驱动 `2'b01`。
- **F-027**：地址解码错误应优先于只读写错误：若地址非对齐或未映射，即使目标落在
  只读寄存器范围，也应返回 `DECERR` 而不是 `SLVERR`，且无副作用。

### 4.4 寄存器语义

- **F-028**：`ID` 读应恒为 `0x4158_494C`；写操作不得改变该值。
- **F-029**：`VERSION` 读应恒为 `0x0001_0000`；写操作不得改变该值。
- **F-030**：`SCRATCH` 和 `SCRATCH2` 应为 32 位可读写寄存器；读返回当前值，写
  按字节选通更新。
- **F-031**：`CTRL` 只有 bit0 `ENABLE` 可写；`CTRL[31:1]` 为保留位，读为 0，
  写忽略。`wstrb[0]=1` 时 bit0 更新为 `wdata[0]`；`wstrb[0]=0` 时 bit0 保持
  不变。
- **F-032**：`STATUS` 为只读寄存器；bit0 应等于当前 `CTRL.ENABLE`，bit1 应等于
  当前 `irq_o`，`STATUS[31:2]` 读为 0。
- **F-033**：`IRQ_STATUS` 只有 bit3:0 为粘滞中断状态；`IRQ_STATUS[31:4]` 读为
  0，写忽略。读 `IRQ_STATUS` 不得清除任何位。
- **F-034**：`IRQ_ENABLE` 只有 bit3:0 可写；`IRQ_ENABLE[31:4]` 读为 0，写忽略。
  `wstrb[0]=1` 时 bit3:0 更新为 `wdata[3:0]`；`wstrb[0]=0` 时保持不变。
- **F-035**：读任何寄存器都不得改变寄存器状态、粘滞位、使能位或 `irq_o`；本规格
  不定义任何读副作用。
- **F-036**：写数据应按 `wstrb` 逐字节应用：`wstrb[i]=1` 时字节 i 更新为
  `wdata[8*i+7:8*i]`；`wstrb[i]=0` 时字节 i 保持不变。
- **F-037**：`CTRL`、`IRQ_STATUS`、`IRQ_ENABLE` 的已实现位都位于字节 0；只有
  `wstrb[0]=1` 才能改变这些位。`wstrb[3:1]` 对这些寄存器的保留字节无效。
- **F-038**：`IRQ_STATUS` 为 W1C：`wstrb[0]=1` 且 `wdata[i]=1` 时清除 bit i；
  `wdata[i]=0` 时保持 bit i；`wstrb[0]=0` 时不清除任何位。W1C 写不得把任何位
  从 0 置为 1。
- **F-039**：若同一 `aclk` 沿既有同步后的 `irq_src_i[i]` 0→1 置位事件，又有对
  `IRQ_STATUS[i]` 的 W1C 清除，则同步置位优先，`IRQ_STATUS[i]` 在该沿后应保持
  为 1。
- **F-040**：`CTRL.ENABLE` 只是软件可见状态位；它不得门控 AXI 访问、寄存器读写、
  `IRQ_STATUS` 置位或清除，也不得门控 `irq_o`。`CTRL.ENABLE` 的变化只影响
  `STATUS` 的 bit0。

### 4.5 中断

- **F-041**：`IRQ_STATUS[i]`（i=0..3）应在对应 bit armed 后，由 2FF 同步后的
  `irq_src_i[i]` 相对 `ff2_q` 发生 0→1 时置 1，并保持为 1 直到 W1C 清除或复位。
- **F-042**：若 `IRQ_STATUS[i]` 被 W1C 清除时同步后的 `irq_src_i[i]` 仍为 1，
  则该位应保持 0，直到同步后的输入先回到 0 再发生新的 0→1。
- **F-043**：`irq_o` 应为组合输出，等于
  `|(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])`；`irq_o` 不得是寄存器输出，不得有
  毛刺过滤或额外同步。
- **F-044**：`irq_o` 应在更新 `IRQ_STATUS` 或 `IRQ_ENABLE` 的 `aclk` 沿之后
  立即反映新值；TB 在该沿之后采样组合 `irq_o`。读事务的 AR 沿为 T，`STATUS`
  数据在 T+1 采样，`rvalid` 在 T+2；因此在 T 更新的 `IRQ_STATUS`/`IRQ_ENABLE`
  对 `STATUS` 读可见（read-after-write at the AR edge），在 T+1 更新的值对该读
  不可见（T+1 为 pre-edge 采样）。复位期间和复位后未使能时应为 0。被
  `IRQ_ENABLE` 屏蔽的 `IRQ_STATUS` 位不得使 `irq_o=1`。
- **F-045**：`irq_src_i` 是异步、level-sensitive、高有效输入，没有最小脉宽要求；
  每个 bit 应经过 `ff1 -> ff2` 两级 `aclk` 同步器，`ff2` 与 `ff2_q` 比较产生
  同步后的 0→1 边沿。同步器不得被旁路。

### 4.6 禁止行为

- **F-046**：模块不得在握手完成前给出响应；不得在 `bvalid` 或 `rvalid` 为 1 且
  对应 READY 为 0 时改变载荷；不得为同一请求产生多个响应。
- **F-047**：模块不得在读操作、`DECERR` 操作、`SLVERR` 操作、非对齐访问或未映射
  访问上改变任何寄存器、粘滞位或 `irq_o`。
- **F-048**：模块不得通过 W1C 写把 `IRQ_STATUS` 置 1；不得在读 `IRQ_STATUS` 时
  清除位；不得对已屏蔽的中断源驱动 `irq_o=1`。
- **F-049**：模块不得把未映射地址别名到已映射寄存器；不得在 `0x000` 到 `0x01C`
  之外返回 `OKAY`。
- **F-050**：模块不得使用 `aclk` 之外的时钟；不得引入除 `irq_src_i` 2FF 和
  复位释放 2FF 之外的 CDC、同步器或异步 FIFO；不得用 `CTRL.ENABLE` 门控寄存器
  访问或中断逻辑。

### 4.7 G1 修订新增需求

- **F-051**：模块应为 `irq_src_i[3:0]` 的每个 bit 实现 `ff1 -> ff2` 两级
  `aclk` 同步器；`ff2` 在输入高后 2 个 `aclk` 采样变为高。边沿检测应比较
  `ff2` 与上一拍的 `ff2_q`，在 `ff2 & ~ff2_q` 时置位对应 `IRQ_STATUS` bit；
  已 armed 时 raw high 到 status set 约为 2-3 个 `aclk` 周期。模块不得在
  `ff1` 或原始 `irq_src_i` 上直接做边沿检测。
- **F-052**：模块应实现 2FF reset synchronizer：`aresetn` 异步拉低内部 `rst_n`，
  内部 `rst_n` 在 `aclk` 上同步释放，释放延迟为 2 个 `aclk` 边沿。内部复位期间
  `awready=wready=arready=0`、`bvalid=rvalid=0`、`bresp=2'b00`、
  `rresp=2'b00`、`rdata=0x0000_0000`、`irq_o=0`；内部复位释放后，空闲通道
  READY=1。
- **F-053**：复位后每个 IRQ bit 应独立处于 unarmed 状态。内部复位释放后
  `arm_count` 从 0 开始：前两个 `aclk` 沿只递增 `arm_count`；从第三个 `aclk`
  沿起，每个 bit i 只有在其 current `ff2[i]` 为低时才置 `armed[i]=1`；arming
  评估当前 `ff2`，不使用 next-state 值。复位期间保持高的 `irq_src_i[i]` 只阻止
  该 bit armed，其他同步为低的 bit 仍应正常 armed。某 bit 在第三个沿仍为高则保持
  unarmed，直到后续某个沿 current `ff2` 为低。高电平 bit 必须先回到低、再出现新的
  同步 0→1 才能置位；复位释放时为低的 bit 按正常 2FF 延迟 armed。
- **F-054**：`IRQ_ENABLE[i]=0` 不得阻止 `IRQ_STATUS[i]` 置位；使能位只屏蔽
  `irq_o`。`IRQ_STATUS` 的 sticky 行为、W1C 清除和读取均与使能位无关。

### 4.8 2-cycle 响应修订新增需求

- **F-055**：读事务应使用固定 2-cycle 流水线：AR 握手沿 T 采样地址；读数据在
  T+1 从寄存器状态采样；`rvalid` 在 T+2 置 1，`rdata`/`rresp` 保持稳定直到
  `rready` 握手。模块不得提前或延后该流水线；内部复位应清除读流水线寄存器。
- **F-056**：写事务应使用固定 2-cycle 响应流水线：AW 与 W 中较晚的握手沿 T 产生
  寄存器副作用；`bvalid` 在 T+2 置 1，`bresp` 保持稳定直到 `bready` 握手。
  模块不得提前或延后该流水线；内部复位应清除写响应流水线寄存器。
- **F-057**：在 `bready=1`/`rready=1` 的背靠背情况下，每个通道约 3 个 `aclk`
  周期完成一个事务（T 请求、T+2 响应握手、T+3 可接受下一请求）。模块应支持 1 个
  写事务和 1 个读事务同时未完成，同通道最多 1 个；不得增加额外等待状态。

---

## 5. 时序与性能

| 参数 | 值 | 条件 |
|---|---|---|
| 时钟域 | 1 个：`aclk` | 除 `irq_src_i` 2FF 和复位释放 2FF 外无 CDC。 |
| 时钟频率目标 | 不设硬目标 | S1 不声称 timing closure。 |
| 写副作用 | T | AW/W 中较晚的握手沿。 |
| 写响应延迟 | 2 个 `aclk` 周期 | T 到 `bvalid=1`（T+2）；`bresp` 稳定到 `bready`。 |
| 读地址采样 | T | AR 握手沿采样地址。 |
| 读数据采样 | T+1 | 从寄存器状态采样；T 的写副作用/W1C/IRQ 置位可见。 |
| 读响应延迟 | 2 个 `aclk` 周期 | T 到 `rvalid=1`（T+2）；`rdata`/`rresp` 稳定到 `rready`。 |
| 写吞吐 | 每 3 个 `aclk` 周期 1 次写 | `bready=1` 背靠背；T+3 接受下一写。 |
| 读吞吐 | 每 3 个 `aclk` 周期 1 次读 | `rready=1` 背靠背；T+3 接受下一读。 |
| 混合吞吐 | 1W+1R 并发；每通道约 3 周期/事务 | 读写通道独立；合计峰值约 2 事务/3 周期。 |
| 等待状态 | 0 | 固定 2-cycle 流水线；无额外等待状态。 |
| IRQ 同步延迟 | 2FF + 第二级边沿检测 | `ff2` 在输入高后 2 个 `aclk` 采样变高；已 armed 时 raw high 到 status set 约 2-3 个 `aclk` 周期；无最小脉宽要求。 |
| `irq_o` 观察点 | 组合输出，更新沿后立即反映新值 | TB 在更新 `IRQ_STATUS`/`IRQ_ENABLE` 的 `aclk` 沿之后采样；`STATUS` 读在 T+1 采样，T 的更新可见，T+1 的更新为 pre-edge。 |
| 内部复位释放 | 2 个 `aclk` 边沿 | 2FF reset synchronizer。 |
| 复位恢复 | 内部复位期间 READY=0；释放后 READY=1 | `aresetn` 异步置位，内部 `rst_n` 同步释放。 |

读和写通道相互独立。一个通道的响应被 `bready` 或 `rready` 阻塞时，另一个通道
仍可继续。

---

## 6. 错误、中断与边界情况

### 6.1 错误响应表

| 条件 | `bresp` / `rresp` | `rdata` | 副作用 |
|---|---|---|---|
| 映射读 | `OKAY` | 寄存器值 | 无 |
| 映射 RW 写 | `OKAY` | N/A | 按字节选通更新 |
| 映射 W1C 写 | `OKAY` | N/A | 清除选中位；同沿同步置位优先 |
| 映射 RO 写 | `SLVERR` | N/A | 无 |
| 非对齐读 | `DECERR` | `0x0000_0000` | 无 |
| 非对齐写 | `DECERR` | N/A | 无 |
| 未映射读 | `DECERR` | `0x0000_0000` | 无 |
| 未映射写 | `DECERR` | N/A | 无 |
| 全零 `wstrb` 写 RW/W1C | `OKAY` | N/A | 无 |
| 全零 `wstrb` 写 RO | `SLVERR` | N/A | 无 |

`rresp` 不会出现 `SLVERR`；读错误只有 `DECERR`。写错误根据地址和访问类型选择
`DECERR` 或 `SLVERR`。

### 6.2 中断事件表

| 事件 | 条件 | 结果 |
|---|---|---|
| 中断源同步上升沿 | 2FF 后的 `irq_src_i[i]` 相对 `ff2_q` 0→1 | `IRQ_STATUS[i]=1`；若 `IRQ_ENABLE[i]=1`，`irq_o=1` |
| 同步延迟 | 原始输入首次采样为高 | 2 个 `aclk` 采样后 `ff2` 变高；下一拍 `ff2_q` 比较产生 0→1；已 armed 时 raw high 到 status set 约 2-3 个 `aclk` 周期 |
| 复位后未 armed | 复位期间或复位释放后某 bit 输入保持高 | 该 bit 忽略；其他同步为低的 bit 正常 armed；该 bit 先低后高才置位 |
| W1C 清除 | `wstrb[0]=1` 且 `wdata[i]=1` | `IRQ_STATUS[i]=0` |
| W1C 写 0 | `wstrb[0]=1` 且 `wdata[i]=0` | `IRQ_STATUS[i]` 不变 |
| W1C 非选中字节 | `wstrb[0]=0` | `IRQ_STATUS` 不变 |
| 同沿同步置位与清除 | 同步置位与 W1C 清除同时发生 | 置位优先，`IRQ_STATUS[i]=1` |
| 读 `IRQ_STATUS` | 任意读 | 无状态变化 |
| 复位 | `aresetn=0` 或内部 `rst_n=0` | `IRQ_STATUS=0`、`IRQ_ENABLE=0`、`irq_o=0`；所有 IRQ bit unarmed |
| 屏蔽 | `IRQ_ENABLE[i]=0` 且 `IRQ_STATUS[i]=1` | `IRQ_STATUS[i]` 仍可置位；`irq_o=0` |

### 6.3 边界情况

- **清除时同步源仍为高**：W1C 清除成功后，`IRQ_STATUS[i]=0`。只要同步后的
  `irq_src_i[i]` 保持 1，状态位不再置位；必须先回到 0 再出现新的同步 0→1。
- **复位释放时某 bit 源为高**：该 bit 被忽略并保持 unarmed，不置位
  `IRQ_STATUS[i]`；其他同步为低的 bit 仍正常独立 armed。该 bit 必须先回到低，
  使同步器稳定并完成该 bit 的 arming，再出现新的 0→1 才能置位。
- **复位释放时某 bit 源为低**：该 bit 在当前 `aclk` 沿的 `ff2` 被观察到低后独立
  armed；其他保持高的 bit 不影响该 bit。之后输入的高电平按正常 2FF + 边沿检测
  延迟置位。
- **Arming sample point**：内部复位释放后 `arm_count=0`；前两个 `aclk` 沿只递增
  `arm_count`；从第三个 `aclk` 沿起，每个 current `ff2[i]` 为低的 bit 置
  `armed[i]=1`。某 bit 在第三个沿仍为高则保持 unarmed，直到后续某个沿 current
  `ff2[i]` 为低。
- **同沿同步置位与清除**：同步置位优先，状态位保持 1。该规则适用于同一 bit。
- **同沿读与写或 IRQ 事件**：读事务 AR 沿为 T，数据在 T+1 采样。T 的写副作用、
  W1C 清除或 IRQ 置位对读可见（read-after-write at the AR edge）；T+1 的写副作用、
  W1C 清除或 IRQ 置位与读数据采样同沿发生，读返回 pre-edge 旧值。
- **内部复位期间事务**：事务被中止，不产生响应；内部复位期间 READY=0；主机在
  内部 `rst_n` 释放后重试。已经发生的副作用被复位值覆盖。
- **`bready=0` 或 `rready=0`**：对应 VALID 和载荷保持稳定；另一通道不受影响。
- **AW 先到或 W 先到**：模块等待另一通道；`bvalid` 不提前置位。
- **全零 `wstrb` 写**：映射 RW/W1C 返回 `OKAY` 但无状态变化；映射 RO 返回
  `SLVERR`。
- **只选 upper lane 写子字寄存器**：`CTRL`、`IRQ_STATUS`、`IRQ_ENABLE` 的已实现
  位不变，响应仍为 `OKAY`。
- **写 `CTRL` 保留位**：保留位保持 0，响应 `OKAY`。
- **写 `IRQ_STATUS` 保留位**：`IRQ_STATUS[31:4]` 保持 0，响应 `OKAY`。
- **写 `IRQ_ENABLE` 保留位**：`IRQ_ENABLE[31:4]` 保持 0，响应 `OKAY`。
- **`CTRL.ENABLE=0`**：AXI 访问、寄存器读写、W1C 和 `irq_o` 均正常；只有
  `STATUS[0]` 反映 0。
- **读写并发**：读和写可以同时未完成；B 和 R 之间没有顺序保证。
- **读 `ID`/`VERSION`**：返回常量；写返回 `SLVERR`。
- **未映射或非对齐地址**：返回 `DECERR`，读数据 0，无副作用；该错误不改变中断
  状态。

---

## 7. 假设

每条假设都需要在 G1 确认。假设不成立时，接口或寄存器映射可能需要重新评审。

| ID | 假设 | G1 处置 |
|---|---|---|
| A1 | AXI4-Lite 主机合规：VALID 与载荷在 READY 前保持稳定；复位期间不驱动 VALID；`bready`、`rready` 可以在任意时刻为 1。 | 确认。 |
| A2 | `irq_src_i` 是异步、level-sensitive、高有效输入，无最小脉宽要求；模块用 2FF synchronizer 同步到 `aclk`。 | 确认（见 `D-05`、`D-21`、`D-24`）。 |
| A3 | `aresetn` 异步置位内部 `rst_n`；内部 `rst_n` 由 2FF reset synchronizer 在 `aclk` 上同步释放。 | 确认（见 `D-22`）。 |
| A4 | 模块只有 `aclk` 一个时钟；只允许 `irq_src_i` 2FF 和复位释放 2FF 两条 CDC 路径。 | 确认（见 `D-20`）。 |
| A5 | `awprot`、`arprot` 被忽略；不实现特权或安全访问检查。 | 确认（见 `D-07`）。 |
| A6 | 只支持 AXI4-Lite；无突发、ID、QoS、Region。 | 确认（task 范围）。 |
| A7 | 最多一个写事务和一个读事务同时未完成；读写通道独立。 | 确认（见 `D-08`）。 |
| A8 | `CTRL.ENABLE` 只是状态位，不门控任何功能。 | 确认（见 `D-06`）。 |
| A9 | 同沿读写采用 read-after-write at the AR edge：T 的写对 T+1 采样读可见，T+1 的写为 pre-edge 旧值；同沿同步 IRQ 置位优先于 W1C 清除。 | 确认（见 `D-04`、`D-11`）。 |
| A10 | 响应延迟固定为 2 个 `aclk` 周期；每通道约 3 周期/事务；无额外等待状态。 | 确认（见 `D-10`、`D-27`、`D-28`）。 |
| A11 | 内部复位期间 READY=0、BVALID/RVALID=0；内部 `rst_n` 释放后 READY=1。 | 确认（见 `D-09`、`D-22`）。 |
| A12 | 某个 `irq_src_i` bit 在复位期间保持高只阻止该 bit armed；其他同步为低的 bit 正常 armed；该 bit 先低后高后才可置位。 | 确认（见 `D-18`、`D-23`）。 |
| A13 | 不设时钟频率、面积、功耗硬目标；S1 不声称 timing closure。 | 确认（task 约束）。 |
| A14 | DFT、低功耗、STA、软件驱动、总线矩阵、DMA 不在范围内。 | 确认（task 范围）。 |
| A15 | `irq_src_i` 是 level-sensitive、高有效，不是 pulse 输入；没有最小脉宽要求。 | 确认（见 `D-24`）。 |
| A16 | IRQ synchronizer 固定为 2FF，边沿检测在第二级 `ff2` 与 `ff2_q` 上；不增加第三级。 | 确认（见 `D-21`）。 |
| A17 | 内部 reset synchronizer 固定为 2FF，内部 `rst_n` 释放延迟为 2 个 `aclk` 边沿。 | 确认（见 `D-22`）。 |
| A18 | `IRQ_STATUS` 在同步边沿置位；`IRQ_ENABLE` 只屏蔽 `irq_o`，屏蔽状态位仍置位。 | 确认（见 `D-16`、`D-26`）。 |
| A19 | `ID=0x4158_494C`、`VERSION=0x0001_0000`，两者都是 RO 常量。 | 确认（见 `D-17`、`D-25`）。 |
| A20 | IRQ arming 是 per-bit；`arm_count` 是全局 2 拍 startup counter：复位释放后从 0 开始，前两个 `aclk` 沿只递增，第三个沿起每个 current `ff2` 为低的 bit 才 armed；arming 评估当前 `ff2`，不使用 next-state 值；高穿复位的 bit 不阻止其他 bit；`ff2` 在输入高后 2 个 `aclk` 采样变高，已 armed 时 raw high 到 status set 约 2-3 个 `aclk` 周期。 | 确认（见 `D-21`、`D-23`）。 |

---

## 8. 待决问题

无未决问题。所有 S1 决策都记录在 `open_questions.md` 的已解决决策表中；假设
A1-A20 已镜像到 `manifest.yaml` 的 `assumptions`。未决问题数量为 0。

G1 之后若需要改变接口信号、地址映射、寄存器字段、错误响应策略或中断语义，必须
重新走 G1 审核。不得通过实现说明或验证代码静默改变契约。

---

## 9. 追踪

| 需求 | 来源 | 可观察行为 / 验证意图 |
|---|---|---|
| F-001 | `task.yaml:scope.in_scope`、冻结接口契约 | 端口列表、方向、位宽检查；lint 结构检查。 |
| F-002 | `task.yaml:scope.in_scope`、单时钟约束 | 结构检查：只有一个时钟；仅两条 2FF CDC 路径。 |
| F-003 | `task_brief.md` §5 复位约束 | 异步置位；内部 `rst_n` 2FF 同步释放；内部复位输出检查。 |
| F-004 | `regmap.yaml` 复位值 | 复位后逐寄存器读值检查；`ID=0x4158_494C`。 |
| F-005 | S1 决策 `D-09`、`D-22` | 内部复位期间 READY=0、VALID=0、载荷=0；释放后 READY=1。 |
| F-006 | S1 决策 `D-12`、`D-22` | 内部复位中止事务；无 B/R；IRQ 同步器和每 bit arming 复位；重试成功。 |
| F-007 | S1 决策 `D-09`、`D-22` | 内部 `rst_n` 释放后空闲和 READY=1；无未请求响应。 |
| F-008 | 冻结接口契约、S1 决策 `D-07` | 遍历 `awprot`/`arprot` 值，响应不受影响。 |
| F-009 | `task.yaml:constraints.cdc`、S1 决策 `D-20` | 结构检查：仅 `irq_src_i` 2FF 和 reset 2FF；无其他 CDC。 |
| F-010 | AXI4-Lite 协议、S1 决策 `D-22` | 内部复位 READY=0；释放后空闲 READY=1；VALID 变化不组合改变 READY。 |
| F-011 | AXI4-Lite 协议 | BVALID 与 BREADY 独立性；稳定性和载荷保持检查。 |
| F-012 | AXI4-Lite 协议 | RVALID 与 RREADY 独立性；稳定性和载荷保持检查。 |
| F-013 | AXI4-Lite 协议、冻结契约 | 握手顺序断言：BVALID 仅在 AW+W 后；RVALID 仅在 AR 后。 |
| F-014 | AXI4-Lite 协议 | 响应计数：每个请求恰好一个 B/R。 |
| F-015 | S1 决策 `D-08` | 同通道第二个请求在响应完成前不被接受；读写可并发。 |
| F-016 | AXI4-Lite 协议 | AW/W 两种顺序测试；读写并发测试；B/R 无顺序检查。 |
| F-017 | S1 决策 `D-10`、`D-27` | 检查写副作用 T、`bvalid` T+2、读地址 T、读数据 T+1、`rvalid` T+2。 |
| F-018 | S1 决策 `D-11` | 同沿读写同地址测试；T 的写对 T+1 采样读可见，T+1 的写返回 pre-edge 旧值。 |
| F-019 | AXI4-Lite 协议 | VALID 为 0 时载荷不参与检查；VALID 为 1 时载荷有效。 |
| F-020 | 冻结寄存器映射 | 8 个偏移读写测试；地址别名扫描。 |
| F-021 | 冻结错误策略 | 非对齐地址读写测试；`rdata=0`、无副作用。 |
| F-022 | 冻结错误策略 | 未映射对齐地址读写测试；`rdata=0`、无副作用。 |
| F-023 | 冻结错误策略 | RO 写测试；`SLVERR`、值不变。 |
| F-024 | 冻结错误策略 | RW/W1C 写测试；`OKAY` 和预期副作用。 |
| F-025 | 冻结错误策略 | 所有映射读测试；`OKAY` 和数据正确。 |
| F-026 | 冻结错误策略 | 响应编码检查；扫描不出现 `2'b01`。 |
| F-027 | S1 决策 `D-01` | 非对齐/未映射且落在 RO 范围的写测试；返回 `DECERR`。 |
| F-028 | `regmap.yaml` `ID` | 读常量；写 `SLVERR` 后仍为常量。 |
| F-029 | `regmap.yaml` `VERSION` | 读常量；写 `SLVERR` 后仍为常量。 |
| F-030 | `regmap.yaml` `SCRATCH`/`SCRATCH2` | 全字和字节选通读写测试。 |
| F-031 | `regmap.yaml` `CTRL` | bit0 写 0/1、保留位写忽略、`wstrb[0]=0` 不改变。 |
| F-032 | `regmap.yaml` `STATUS` | bit0 跟随 `CTRL.ENABLE`；bit1 跟随 `irq_o`；高位为 0。 |
| F-033 | `regmap.yaml` `IRQ_STATUS` | 粘滞位读写测试；高位为 0；读不清除。 |
| F-034 | `regmap.yaml` `IRQ_ENABLE` | bit3:0 读写；高位忽略；`wstrb[0]=0` 不改变。 |
| F-035 | 冻结读语义、S1 决策 `D-15` | 读前后状态快照比较；无读副作用。 |
| F-036 | 冻结字节选通语义 | 16 种 `wstrb` 组合写入 `SCRATCH`/`SCRATCH2` 检查。 |
| F-037 | `regmap.yaml` 字段位置 | 子字寄存器 upper-lane 写测试；已实现位不变。 |
| F-038 | 冻结 W1C 语义 | W1C 写 0/1、非选中字节、保留位测试。 |
| F-039 | S1 决策 `D-04` | 同沿同步置位与 W1C 清除测试；状态位保持 1。 |
| F-040 | S1 决策 `D-06` | `CTRL.ENABLE=0/1` 下 AXI、W1C、IRQ 行为一致。 |
| F-041 | 冻结中断语义、S1 决策 `D-21` | 对应 bit armed 后 2FF `ff2`/`ff2_q` 0→1 测试；粘滞保持。 |
| F-042 | 冻结中断语义、S1 决策 `D-21` | 同步源保持高时清除；无反跳置位；先低后高再置位。 |
| F-043 | 冻结中断语义 | 遍历状态/使能组合，检查 `irq_o` 等于 OR 表达式。 |
| F-044 | S1 决策 `D-16`、`D-26` | 状态/使能更新沿后观察 `irq_o`；`STATUS` 数据 T+1 采样、`rvalid` T+2；T 的更新可见，T+1 为 pre-edge；屏蔽状态仍置位。 |
| F-045 | S1 决策 `D-05`、`D-21` | 2FF 同步 + `ff2`/`ff2_q` 边沿检测；无最小脉宽；不旁路同步器。 |
| F-046 | AXI4-Lite 协议、禁止行为 | 负向断言：无提前/重复响应；阻塞时载荷稳定。 |
| F-047 | 冻结契约、禁止行为 | 读/错误/非对齐/未映射访问前后状态快照比较。 |
| F-048 | 冻结 W1C/中断语义、禁止行为 | W1C 不能置位；读不清除；屏蔽源不驱动 `irq_o`。 |
| F-049 | 冻结地址映射、禁止行为 | 全地址空间扫描；映射外不返回 `OKAY`。 |
| F-050 | `task.yaml:out_of_scope`、禁止行为 | 结构检查：仅两条 2FF CDC、`CTRL.ENABLE` 不门控。 |
| F-051 | `task.yaml:constraints.cdc`、S1 决策 `D-21` | 2FF 结构检查；`ff2` 2 拍后变高；`ff2`/`ff2_q` 边沿检测；已 armed 时 raw high 到 status set 约 2-3 拍；原始输入不直接置位。 |
| F-052 | `task.yaml:constraints.cdc`、S1 决策 `D-22` | reset 2FF 结构检查；内部复位 READY=0 窗口；释放后 READY=1。 |
| F-053 | `task_brief.md` §7、S1 决策 `D-18`、`D-23` | 每 bit arming；当前 `ff2` 低才 armed；某 bit 高穿复位只阻止该 bit；其他低 bit 正常 armed；该 bit 先低后高才置位。 |
| F-054 | `task_brief.md` §7、S1 决策 `D-26` | 屏蔽状态仍置位；仅 `irq_o` 被屏蔽。 |
| F-055 | `task.yaml:constraints.timing`、S1 决策 `D-27` | 读流水线：AR T、数据 T+1、`rvalid` T+2；内部复位清流水线。 |
| F-056 | `task.yaml:constraints.timing`、S1 决策 `D-27` | 写流水线：副作用 T、`bvalid` T+2；内部复位清流水线。 |
| F-057 | `task.yaml:constraints.timing`、S1 决策 `D-28` | 每通道约 3 周期/事务；1W+1R 并发、同通道 1 outstanding。 |

---

## 10. 参考模型说明

`model.py` 是本规格的可执行事务级参考模型，供 testbench 做 scoreboard 和早期
规格检查。

### 10.1 模型边界与 API

模型是**寄存器事务级、IRQ pipeline cycle-aware**。寄存器读写立即生效；2-cycle
AXI 响应流水线由 TB 建模，模型用 `WRITE_LATENCY=2`、`READ_LATENCY=2` 记录契约。
IRQ 输入通过 `sample_irq_src()` 一次建模一个 `aclk` 采样，包含 2FF 同步、第二级
边沿检测和复位后 arming。模型建模：

- 寄存器读写、访问规则和副作用。
- 地址解码、`OKAY`/`SLVERR`/`DECERR` 响应。
- 字节选通、W1C 清除、粘滞中断置位、使能掩码和 `irq_o`。
- 复位值、IRQ 2FF 状态、`ff2_q` 边沿检测、每 bit armed 状态和全局 startup counter。

TB 使用的 API：

- `reset()`
- `read(addr) -> (data, resp)`
- `write(addr, data, strb=0xF) -> resp`
- `sample_irq_src(raw) -> rising_mask`
- `irq_o() -> int`
- `status() -> int`
- `read_reg(name)` / `write_reg(name, data, strb=0xF)`

定时常量：`WRITE_LATENCY=2`、`READ_LATENCY=2`；每通道约 3 周期/事务、1W+1R
并发由时序契约和 TB 检查，不由事务模型产生周期级波形。

`reset()` 将 `sync_ff1`、`sync_ff2`、`sync_q` 清 0，`arm_count=0`，
`armed=[False, False, False, False]`。`sample_irq_src(raw)` 每个 `aclk` 周期只能
调用一次。`sample_irq_src()` 的采样、移位、`ff2_q` 比较、全局 startup counter 和
每 bit arming 顺序是 IRQ 行为的参考定义；arming 评估当前 `ff2`，不使用
next-state 值。RTL 应与该模型在同步边沿和事务边界上一致。

响应编码：`OKAY=0`、`SLVERR=2`、`DECERR=3`。

### 10.2 周期精度限制

模型不声称以下行为周期精确：

- AXI 握手时序、READY/VALID 的周期级行为、响应延迟和通道波形。固定 2-cycle
  响应流水线由 `WRITE_LATENCY=2`、`READ_LATENCY=2` 记录；TB 建模 T/T+1/T+2。
- 同一 `aclk` 沿的同步置位与 W1C 清除仲裁。模型按调用顺序应用操作；TB 若要建模
  “同步置位优先”，应在同一边沿先调用 `write()` 清除，再调用
  `sample_irq_src()`。
- 同一 `aclk` 沿的读与写或 IRQ 事件顺序。模型按调用顺序建模 read-after-write：
  * 同沿 T 的 write 对 T 的 read 可见：先 `write()`，再 `read()`；
  * T 的 read 后接 T+1 的 write：先 `read()`，再 `write()`，读返回 pre-edge 旧值；
  * T 的 W1C/IRQ 置位对读可见：先 `write()`/`sample_irq_src()`，再 `read()`；
  * T+1 的 W1C/IRQ 置位对 T 读不可见：先 `read()`，再
    `write()`/`sample_irq_src()`。
- IRQ 2FF 的亚稳态、异步输入相对 `aclk` 的建立/保持和实际采样时刻；模型用理想
  离散采样表示。
- 内部 2FF reset synchronizer 的模拟释放窗口；`reset()` 表示内部复位释放后的
  状态。
- X 传播、亚稳态和异步复位时序。
- `bready`、`rready` 背压下的周期级停顿。

寄存器的架构状态、字节选通结果、W1C 结果、粘滞位、使能位和 `irq_o` 在事务边界
上精确建模。

### 10.3 自检

模型包含确定性 `selftest()`。运行：

```bash
python3 flow/tasks/AXI_LITE_REGFILE/S1_spec/model.py
```

自检覆盖复位值（含 `ID=0x4158_494C`）、RO 写、RW 读写、字节选通、W1C、粘滞
同步上升沿、清除后同步源保持高、使能掩码、`STATUS`、`irq_o`、地址错误和复位
恢复；并覆盖复位期间高电平被忽略直到先低后高、低电平复位释放后按 2FF 延迟置位、
高电平保持不重复触发、同沿同步置位优先（`write()` 后 `sample_irq_src()`）、
屏蔽状态仍置位、同沿 read-after-write（先 `write()` 后 `read()`）与 T+1 pre-edge
（先 `read()` 后 `write()`），以及 per-bit arming（bit3 高穿复位时 bits0-2 仍
独立 armed 并响应脉冲，bit3 保持 blocked 直到先低后高）。通过时打印一行 `PASS` 并以状态 0
退出；失败时打印 traceback 并以非零状态退出。运行输出同时写入
`S1_spec/evidence/model_selftest.log`。

---

## 11. 范围外

以下内容明确不在本规格范围内：

- 多 outstanding、AXI4 突发、ID、QoS、Region。
- 多时钟设计；除 `irq_src_i` 2FF 和复位释放 2FF 之外的 CDC、异步 FIFO、同步器。
- 低功耗、DFT、STA、门控时钟。
- 软件驱动、总线矩阵、DMA。
- AXI 保护属性检查。
- 中断聚合、中断优先级、中断向量。
- 可配置地址映射或可配置寄存器宽度。
