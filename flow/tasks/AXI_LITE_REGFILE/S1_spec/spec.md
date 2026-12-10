# 规格说明：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S1_spec` |
| Gate | `G1` |
| Owner | `spec-modeler` |
| Status | Ready for G1 review |
| Spec version | 1 |
| Inputs | `flow/tasks/AXI_LITE_REGFILE/task.yaml`、`flow/tasks/AXI_LITE_REGFILE/S0_intake/task_brief.md`、`flow/tasks/AXI_LITE_REGFILE/S0_intake/manifest.yaml` |
| Companion artifacts | `regmap.yaml`、`model.py`、`open_questions.md`、`grill.md` |

本文档是 G1 契约。功能需求 ID（`F-xxx`）稳定不变，验证计划只能引用这些 ID。
G1 之后任何接口信号或寄存器映射变更都必须重新走 G1 审核。

---

## 1. 目的与范围

`AXI_LITE_REGFILE` 是一个可综合的 AXI4-Lite 从端寄存器文件，作为 v0.2 工作流的
独立验证样本。软件通过 32 位 AXI4-Lite 访问 8 个 32 位寄存器，完成标识读取、
scratch 数据存取、使能状态观察、4 位粘滞中断状态管理以及中断使能控制。模块输出
一个组合中断 `irq_o`。

模块只有 `aclk` 一个时钟域。`aresetn` 低有效，异步置位，同步释放由外部保证。

### 1.1 In scope

- AXI4-Lite 从端，32 位数据，12 位字节地址（4 KB 空间）。
- 8 个 32 位寄存器：3 个 RO、4 个 RW、1 个 W1C。
- AW/W/B 与 AR/R 独立通道，单 outstanding。
- 4 位粘滞中断源、使能掩码、W1C 清除、组合 `irq_o`。
- 字节选通、非对齐/未映射地址错误响应、RO 写 `SLVERR`。
- 复位值、通道稳定性、无组合 VALID/READY 依赖。
- 单时钟、无 CDC。

### 1.2 Out of scope

- AXI4 突发、ID、QoS、Region、多 outstanding。
- 多时钟、CDC、异步 FIFO、同步器。
- 低功耗、DFT、STA、门控时钟。
- 软件驱动、总线矩阵、DMA。
- AXI 保护属性（特权/安全）检查。

---

## 2. 接口契约

### 2.1 信号表

所有输入在 `aclk` 上升沿采样。除 `irq_o` 外，所有输出都是 `aclk` 同步输出。
`irq_o` 是组合输出，其输入为 `aclk` 域寄存器状态。

| 信号 | 方向 | 位宽 | 时钟/复位域 | 复位值 | 说明 |
|---|---:|---:|---|---|---|
| `aclk` | input | 1 | Clock | N/A | 唯一时钟。 |
| `aresetn` | input | 1 | 异步置位、同步释放（外部保证） | N/A | 低有效复位。 |
| `awaddr` | input | 12 | `aclk` | N/A | 写地址，字节地址。 |
| `awprot` | input | 3 | `aclk` | N/A | 写保护属性，忽略。 |
| `awvalid` | input | 1 | `aclk` | N/A | 写地址有效。 |
| `awready` | output | 1 | `aclk` | `1` | 写地址就绪。 |
| `wdata` | input | 32 | `aclk` | N/A | 写数据。 |
| `wstrb` | input | 4 | `aclk` | N/A | 写字节选通，每字节一位。 |
| `wvalid` | input | 1 | `aclk` | N/A | 写数据有效。 |
| `wready` | output | 1 | `aclk` | `1` | 写数据就绪。 |
| `bresp` | output | 2 | `aclk` | `2'b00` | 写响应；仅在 `bvalid=1` 时有效。 |
| `bvalid` | output | 1 | `aclk` | `0` | 写响应有效。 |
| `bready` | input | 1 | `aclk` | N/A | 写响应就绪。 |
| `araddr` | input | 12 | `aclk` | N/A | 读地址，字节地址。 |
| `arprot` | input | 3 | `aclk` | N/A | 读保护属性，忽略。 |
| `arvalid` | input | 1 | `aclk` | N/A | 读地址有效。 |
| `arready` | output | 1 | `aclk` | `1` | 读地址就绪。 |
| `rdata` | output | 32 | `aclk` | `0x0000_0000` | 读数据；仅在 `rvalid=1` 时有效。 |
| `rresp` | output | 2 | `aclk` | `2'b00` | 读响应；仅在 `rvalid=1` 时有效。 |
| `rvalid` | output | 1 | `aclk` | `0` | 读响应有效。 |
| `rready` | input | 1 | `aclk` | N/A | 读响应就绪。 |
| `irq_src_i` | input | 4 | `aclk`（外部保证同步） | N/A | 4 位中断源，上升沿置位粘滞状态。 |
| `irq_o` | output | 1 | 组合，源自 `aclk` 状态 | `0` | 中断输出，高有效。 |

`bresp`、`rresp`、`rdata` 只在对应 VALID 为 1 时构成有效载荷。VALID 为 0 时载荷
不参与协议检查。

### 2.2 AXI4-Lite 协议规则

1. 模块只实现 AXI4-Lite。没有 `awid`、`wid`、`bid`、`arid`、`rid`、`awlen`、
   `awsize`、`awburst`、`arlen`、`arsize`、`arburst`、`awqos`、`arqos`、
   `awregion`、`arregion` 端口。
2. 写通道和读通道相互独立。模块最多允许一个写事务和一个读事务同时未完成；同一
   通道不得有第二个未完成事务。
3. 空闲时 `awready`、`wready`、`arready` 为 1。READY 不得组合依赖对应 VALID；
   READY 一旦为 1，应在握手完成前保持为 1，复位可以覆盖该规则。
4. AW 和 W 可以任意顺序到达，间隔任意多个 `aclk` 周期。`bvalid` 只能在同一次写
   事务的 AW 和 W 都握手后置位。
5. `bvalid` 不得组合依赖 `bready`。`bvalid` 一旦为 1，应保持到 `bready` 握手，
   期间 `bresp` 稳定。
6. AR 握手后，`rvalid` 在最晚下一个 `aclk` 周期置位。`rvalid` 不得组合依赖
   `rready`。`rvalid` 一旦为 1，应保持到 `rready` 握手，期间 `rdata`、`rresp`
   稳定。
7. 每个被接受的写事务只产生一个 B 响应；每个被接受的读事务只产生一个 R 响应。
   B 和 R 之间没有顺序保证。
8. 写事务的寄存器副作用在 AW 与 W 中较晚的握手沿发生。`bvalid` 在该沿之后的
   第一个 `aclk` 周期为 1。读数据在 AR 握手沿采样，`rvalid` 在该沿之后的第一个
   `aclk` 周期为 1。模块不增加额外等待状态。
9. 若读和写在同一 `aclk` 沿完成握手并访问同一地址，读数据反映该沿之前的寄存器
   值（read-before-write）。同沿 W1C 清除不改变该读返回值。
10. 复位期间 `bvalid=0`、`rvalid=0`；复位中止任何未完成事务，不产生响应。主机
    在复位释放后重新发起事务。
11. `irq_src_i` 由外部保证同步于 `aclk`。模块在每个 `aclk` 上升沿采样该输入，
    不插入同步器。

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
- 不得使用 `aclk` 之外的时钟，不得引入 CDC。

---

## 3. 寄存器映射

权威寄存器映射是 `regmap.yaml`。摘要如下：

| Offset | Name | Access | Reset | 用途 |
|---:|---|---|---:|---|
| `0x000` | `ID` | RO | `0x4158_4C52` | 模块标识常量。 |
| `0x004` | `SCRATCH` | RW | `0x0000_0000` | 通用 scratch 数据。 |
| `0x008` | `CTRL` | RW | `0x0000_0000` | bit0 `ENABLE`；其余保留。 |
| `0x00C` | `STATUS` | RO | `0x0000_0000` | bit0=`CTRL.ENABLE`，bit1=`irq_o`。 |
| `0x010` | `IRQ_STATUS` | W1C | `0x0000_0000` | 4 位粘滞中断状态。 |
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
- **F-002**：模块应只使用 `aclk` 一个时钟；所有寄存器、粘滞位、边沿检测状态和
  AXI 响应状态应在 `aclk` 上升沿更新。模块不得包含任何 CDC 或第二个时钟。
- **F-003**：`aresetn` 应为低有效复位，异步置位；同步释放由外部保证。
  `aresetn` 为低时，模块应异步复位所有寄存器和输出，且不要求 `aclk` 翻转。
- **F-004**：复位后寄存器值应为：`ID=0x4158_4C52`、`VERSION=0x0001_0000`、
  `SCRATCH=0x0000_0000`、`SCRATCH2=0x0000_0000`、`CTRL=0x0000_0000`、
  `STATUS=0x0000_0000`、`IRQ_STATUS=0x0000_0000`、
  `IRQ_ENABLE=0x0000_0000`。
- **F-005**：复位期间 AXI 输出应为：`awready=1`、`wready=1`、`arready=1`、
  `bvalid=0`、`rvalid=0`、`bresp=2'b00`、`rresp=2'b00`、
  `rdata=0x0000_0000`；`irq_o=0`。
- **F-006**：若 `aresetn` 在事务处理中置低，模块应放弃该事务：不产生 B 或 R
  响应，不保留部分 AW/W/AR 状态；已经发生的寄存器副作用被复位值覆盖。主机应在
  复位释放后重新发起事务。
- **F-007**：`aresetn` 释放后，模块应处于空闲状态；`awready`、`wready`、
  `arready` 应保持为 1，`bvalid`、`rvalid` 应为 0。模块不得在复位释放后产生
  未经请求的响应。
- **F-008**：`awprot[2:0]` 和 `arprot[2:0]` 应被忽略；模块不得因保护属性产生
  `SLVERR` 或 `DECERR`，也不得实现特权或安全访问检查。
- **F-009**：模块不得使用 `aclk` 之外的任何时钟，不得包含异步 FIFO、同步器或
  跨时钟域路径；`irq_src_i` 由外部保证同步于 `aclk`。

### 4.2 AXI 通道行为

- **F-010**：`awready`、`wready`、`arready` 在对应通道空闲时应为 1，且不得组合
  依赖 `awvalid`、`wvalid`、`arvalid`。READY 一旦为 1，应在对应 VALID 握手完成
  前保持为 1；复位可以覆盖该规则。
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
- **F-017**：写事务的寄存器副作用应在 AW 与 W 中较晚的握手沿发生；`bvalid` 应在
  该沿之后的第一个 `aclk` 周期为 1。读数据应在 AR 握手沿采样，`rvalid` 应在该沿
  之后的第一个 `aclk` 周期为 1。模块不得增加额外等待状态。写事务使用 AW 握手沿
  采样的地址和 W 握手沿采样的数据与字节选通。
- **F-018**：读数据应反映 AR 握手沿之前的寄存器状态。若读和写在同一 `aclk` 沿
  完成握手并访问同一地址，读数据应反映该沿之前的寄存器值（read-before-write）；
  同沿的写副作用、W1C 清除或 `irq_src_i` 上升沿都不得改变该读返回值。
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

- **F-028**：`ID` 读应恒为 `0x4158_4C52`；写操作不得改变该值。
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
- **F-039**：若同一 `aclk` 沿既有 `irq_src_i[i]` 的 0→1 上升沿，又有对
  `IRQ_STATUS[i]` 的 W1C 清除，则置位优先，`IRQ_STATUS[i]` 在该沿后应保持为 1。
- **F-040**：`CTRL.ENABLE` 只是软件可见状态位；它不得门控 AXI 访问、寄存器读写、
  `IRQ_STATUS` 置位或清除，也不得门控 `irq_o`。`CTRL.ENABLE` 的变化只影响
  `STATUS` 的 bit0。

### 4.5 中断

- **F-041**：`IRQ_STATUS[i]`（i=0..3）应在 `irq_src_i[i]` 相对上一个 `aclk`
  采样值发生 0→1 上升沿时置 1，并保持为 1 直到 W1C 清除或复位。
- **F-042**：若 `IRQ_STATUS[i]` 被 W1C 清除时 `irq_src_i[i]` 仍为 1，则该位应
  保持 0，直到 `irq_src_i[i]` 先回到 0 再发生新的 0→1 上升沿。
- **F-043**：`irq_o` 应为组合输出，等于
  `|(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])`；`irq_o` 不得是寄存器输出，不得有
  毛刺过滤或额外同步。
- **F-044**：`irq_o` 应在 `IRQ_STATUS` 或 `IRQ_ENABLE` 更新的同一 `aclk` 周期
  反映新值；复位期间和复位后未使能时应为 0。被 `IRQ_ENABLE` 屏蔽的
  `IRQ_STATUS` 位不得使 `irq_o=1`。
- **F-045**：`irq_src_i` 应在每个 `aclk` 上升沿采样；复位后第一个采样沿的参考
  值应为 0，因此若复位释放后 `irq_src_i[i]` 为 1，应视为一次 0→1 上升沿并置位
  `IRQ_STATUS[i]`。

### 4.6 禁止行为

- **F-046**：模块不得在握手完成前给出响应；不得在 `bvalid` 或 `rvalid` 为 1 且
  对应 READY 为 0 时改变载荷；不得为同一请求产生多个响应。
- **F-047**：模块不得在读操作、`DECERR` 操作、`SLVERR` 操作、非对齐访问或未映射
  访问上改变任何寄存器、粘滞位或 `irq_o`。
- **F-048**：模块不得通过 W1C 写把 `IRQ_STATUS` 置 1；不得在读 `IRQ_STATUS` 时
  清除位；不得对已屏蔽的中断源驱动 `irq_o=1`。
- **F-049**：模块不得把未映射地址别名到已映射寄存器；不得在 `0x000` 到 `0x01C`
  之外返回 `OKAY`。
- **F-050**：模块不得使用 `aclk` 之外的时钟，不得引入 CDC，不得用
  `CTRL.ENABLE` 门控寄存器访问或中断逻辑。

---

## 5. 时序与性能

| 参数 | 值 | 条件 |
|---|---|---|
| 时钟域 | 1 个：`aclk` | 无 CDC。 |
| 时钟频率目标 | 不设硬目标 | S1 不声称 timing closure。 |
| 写响应延迟 | 1 个 `aclk` 周期 | 从 AW/W 中较晚的握手沿到 `bvalid=1`。 |
| 读响应延迟 | 1 个 `aclk` 周期 | 从 AR 握手沿到 `rvalid=1`。 |
| 写吞吐 | 每 2 个 `aclk` 周期 1 次写 | `bready=1` 且背靠背请求。 |
| 读吞吐 | 每 2 个 `aclk` 周期 1 次读 | `rready=1` 且背靠背请求。 |
| 混合吞吐 | 峰值每 `aclk` 周期 1 次事务 | 读和写同时进行，各自每 2 周期一次。 |
| 等待状态 | 0 | 固定 1 周期响应。 |
| 复位恢复 | 复位期间 READY 为 1；释放后立即可接受请求 | 主机在复位期间保持 VALID 为 0。 |

读和写通道相互独立。一个通道的响应被 `bready` 或 `rready` 阻塞时，另一个通道
仍可继续。

---

## 6. 错误、中断与边界情况

### 6.1 错误响应表

| 条件 | `bresp` / `rresp` | `rdata` | 副作用 |
|---|---|---|---|
| 映射读 | `OKAY` | 寄存器值 | 无 |
| 映射 RW 写 | `OKAY` | N/A | 按字节选通更新 |
| 映射 W1C 写 | `OKAY` | N/A | 清除选中位；同沿上升沿置位优先 |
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
| 中断源上升沿 | `irq_src_i[i]` 相对上一采样值 0→1 | `IRQ_STATUS[i]=1`；若 `IRQ_ENABLE[i]=1`，`irq_o=1` |
| W1C 清除 | `wstrb[0]=1` 且 `wdata[i]=1` | `IRQ_STATUS[i]=0` |
| W1C 写 0 | `wstrb[0]=1` 且 `wdata[i]=0` | `IRQ_STATUS[i]` 不变 |
| W1C 非选中字节 | `wstrb[0]=0` | `IRQ_STATUS` 不变 |
| 同沿置位与清除 | 上升沿与 W1C 清除同时发生 | 置位优先，`IRQ_STATUS[i]=1` |
| 读 `IRQ_STATUS` | 任意读 | 无状态变化 |
| 复位 | `aresetn=0` | `IRQ_STATUS=0`、`IRQ_ENABLE=0`、`irq_o=0` |
| 屏蔽 | `IRQ_ENABLE[i]=0` 且 `IRQ_STATUS[i]=1` | `irq_o=0`，状态位仍为 1 |

### 6.3 边界情况

- **清除时源仍为高**：W1C 清除成功后，`IRQ_STATUS[i]=0`。只要
  `irq_src_i[i]` 保持 1，状态位不再置位；必须先回到 0 再出现新的 0→1 上升沿。
- **复位释放时源为高**：复位后第一个采样沿的参考值为 0，因此
  `irq_src_i[i]=1` 被视为上升沿并置位 `IRQ_STATUS[i]`。
- **同沿置位与清除**：置位优先，状态位保持 1。该规则适用于同一 bit。
- **同沿读与写或 IRQ 事件**：读数据反映该沿之前的寄存器值；写副作用、W1C 清除
  和 `irq_src_i` 上升沿都不改变读返回值。
- **复位期间事务**：事务被中止，不产生响应；主机重试。已经发生的副作用被复位
  值覆盖。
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
| A2 | `irq_src_i` 同步于 `aclk`，由外部保证；模块不插入同步器。 | 确认（见 `D-05`）。 |
| A3 | `aresetn` 异步置位，同步释放由外部保证。 | 确认（task 约束）。 |
| A4 | 模块只有 `aclk` 一个时钟；无 CDC。 | 确认（task 范围）。 |
| A5 | `awprot`、`arprot` 被忽略；不实现特权或安全访问检查。 | 确认（见 `D-07`）。 |
| A6 | 只支持 AXI4-Lite；无突发、ID、QoS、Region。 | 确认（task 范围）。 |
| A7 | 最多一个写事务和一个读事务同时未完成；读写通道独立。 | 确认（见 `D-08`）。 |
| A8 | `CTRL.ENABLE` 只是状态位，不门控任何功能。 | 确认（见 `D-06`）。 |
| A9 | 同沿读写采用 read-before-write；同沿 W1C 与上升沿采用置位优先。 | 确认（见 `D-04`、`D-11`）。 |
| A10 | 响应延迟固定为 1 个 `aclk` 周期；无等待状态。 | 确认（见 `D-10`）。 |
| A11 | 复位期间 READY 为 1；BVALID/RVALID 为 0。 | 确认（见 `D-09`）。 |
| A12 | 复位释放后 `irq_src_i` 的高电平视为一次上升沿。 | 确认（见 `D-05`）。 |
| A13 | 不设时钟频率、面积、功耗硬目标；S1 不声称 timing closure。 | 确认（task 约束）。 |
| A14 | DFT、低功耗、STA、软件驱动、总线矩阵、DMA 不在范围内。 | 确认（task 范围）。 |

---

## 8. 待决问题

无未决问题。所有 S1 决策都记录在 `open_questions.md` 的已解决决策表中，并镜像到
`manifest.yaml` 的假设。未决问题数量为 0。

G1 之后若需要改变接口信号、地址映射、寄存器字段、错误响应策略或中断语义，必须
重新走 G1 审核。不得通过实现说明或验证代码静默改变契约。

---

## 9. 追踪

| 需求 | 来源 | 可观察行为 / 验证意图 |
|---|---|---|
| F-001 | `task.yaml:scope.in_scope`、冻结接口契约 | 端口列表、方向、位宽检查；lint 结构检查。 |
| F-002 | `task.yaml:scope.in_scope`、单时钟约束 | 结构检查：只有一个时钟；无 CDC。 |
| F-003 | `task_brief.md` §5 复位约束 | 异步置位测试；复位期间输出检查。 |
| F-004 | `regmap.yaml` 复位值 | 复位后逐寄存器读值检查。 |
| F-005 | S1 决策 `D-09` | 复位期间 AXI 输出和 `irq_o` 检查。 |
| F-006 | S1 决策 `D-12` | 事务中途复位：无响应、无残留状态；重试成功。 |
| F-007 | S1 决策 `D-09` | 复位释放后空闲和 READY 检查；无未请求响应。 |
| F-008 | 冻结接口契约、S1 决策 `D-07` | 遍历 `awprot`/`arprot` 值，响应不受影响。 |
| F-009 | `task.yaml:out_of_scope`、S1 决策 `D-05` | 结构检查：单时钟；无同步器/异步 FIFO。 |
| F-010 | AXI4-Lite 协议 | READY 在空闲时为 1；VALID 变化不组合改变 READY。 |
| F-011 | AXI4-Lite 协议 | BVALID 与 BREADY 独立性；稳定性和载荷保持检查。 |
| F-012 | AXI4-Lite 协议 | RVALID 与 RREADY 独立性；稳定性和载荷保持检查。 |
| F-013 | AXI4-Lite 协议、冻结契约 | 握手顺序断言：BVALID 仅在 AW+W 后；RVALID 仅在 AR 后。 |
| F-014 | AXI4-Lite 协议 | 响应计数：每个请求恰好一个 B/R。 |
| F-015 | S1 决策 `D-08` | 同通道第二个请求在响应完成前不被接受；读写可并发。 |
| F-016 | AXI4-Lite 协议 | AW/W 两种顺序测试；读写并发测试；B/R 无顺序检查。 |
| F-017 | S1 决策 `D-10` | 测量请求握手到 VALID 的周期数；副作用时刻检查。 |
| F-018 | S1 决策 `D-11` | 同沿读写同地址测试；读返回旧值。 |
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
| F-039 | S1 决策 `D-04` | 同沿上升沿与 W1C 清除测试；状态位保持 1。 |
| F-040 | S1 决策 `D-06` | `CTRL.ENABLE=0/1` 下 AXI、W1C、IRQ 行为一致。 |
| F-041 | 冻结中断语义 | 四位源逐个上升沿测试；粘滞保持。 |
| F-042 | 冻结中断语义 | 源保持高时清除；无反跳置位；先低后高再置位。 |
| F-043 | 冻结中断语义 | 遍历状态/使能组合，检查 `irq_o` 等于 OR 表达式。 |
| F-044 | S1 决策 `D-16` | 状态/使能更新同周期观察 `irq_o`；屏蔽测试。 |
| F-045 | S1 决策 `D-05`、`D-18` | 复位释放时源为高测试；第一个采样沿置位。 |
| F-046 | AXI4-Lite 协议、禁止行为 | 负向断言：无提前/重复响应；阻塞时载荷稳定。 |
| F-047 | 冻结契约、禁止行为 | 读/错误/非对齐/未映射访问前后状态快照比较。 |
| F-048 | 冻结 W1C/中断语义、禁止行为 | W1C 不能置位；读不清除；屏蔽源不驱动 `irq_o`。 |
| F-049 | 冻结地址映射、禁止行为 | 全地址空间扫描；映射外不返回 `OKAY`。 |
| F-050 | `task.yaml:out_of_scope`、禁止行为 | 结构检查：单时钟、无 CDC、`CTRL.ENABLE` 不门控。 |

---

## 10. 参考模型说明

`model.py` 是本规格的可执行事务级参考模型，供 testbench 做 scoreboard 和早期
规格检查。

### 10.1 模型边界与 API

模型是**事务级、cycle-approximate**。它建模：

- 寄存器读写、访问规则和副作用。
- 地址解码、`OKAY`/`SLVERR`/`DECERR` 响应。
- 字节选通、W1C 清除、粘滞中断置位、使能掩码和 `irq_o`。
- 复位值。

TB 使用的 API：

- `reset()`
- `read(addr) -> (data, resp)`
- `write(addr, data, strb=0xF) -> resp`
- `set_irq_sources(value)`
- `irq_o() -> int`
- `status() -> int`
- `read_reg(name)` / `write_reg(name, data, strb=0xF)`

响应编码：`OKAY=0`、`SLVERR=2`、`DECERR=3`。

### 10.2 周期精度限制

模型不声称以下行为周期精确：

- AXI 握手时序、READY/VALID 的周期级行为、响应延迟和通道波形。
- 同一 `aclk` 沿的置位与 W1C 清除仲裁。模型按调用顺序应用操作；TB 若要建模
  “置位优先”，应在同一边沿先调用 `write()` 清除，再调用 `set_irq_sources()`。
- 同一 `aclk` 沿的读与写或 IRQ 事件顺序。TB 若要建模 read-before-write 或
  read-before-event，应在同一边沿先调用 `read()`，再调用 `write()` 或
  `set_irq_sources()`。
- X 传播、亚稳态和异步复位时序。
- `bready`、`rready` 背压下的周期级停顿。

寄存器的架构状态、字节选通结果、W1C 结果、粘滞位、使能位和 `irq_o` 在事务边界
上精确建模。

### 10.3 自检

模型包含确定性 `selftest()`。运行：

```bash
python3 flow/tasks/AXI_LITE_REGFILE/S1_spec/model.py
```

自检覆盖复位值、RO 写、RW 读写、字节选通、W1C、粘滞上升沿、清除后源保持高、
使能掩码、`STATUS`、`irq_o`、地址错误和复位恢复。通过时打印一行 `PASS` 并以
状态 0 退出；失败时打印 traceback 并以非零状态退出。运行输出同时写入
`S1_spec/evidence/model_selftest.log`。

---

## 11. 范围外

以下内容明确不在本规格范围内：

- 多 outstanding、AXI4 突发、ID、QoS、Region。
- 多时钟、CDC、异步 FIFO、同步器。
- 低功耗、DFT、STA、门控时钟。
- 软件驱动、总线矩阵、DMA。
- AXI 保护属性检查。
- 中断聚合、中断优先级、中断向量。
- 可配置地址映射或可配置寄存器宽度。
