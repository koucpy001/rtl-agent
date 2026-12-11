# S0 任务简报：AXI_LITE_REGFILE

## 1. 请求

实现一个可综合的 AXI4-Lite 从端寄存器文件，作为 v0.2 工作流的独立验证样本。目标是覆盖 AXI4-Lite 五通道握手、寄存器读写、字节选通、W1C、错误响应、粘滞中断，以及两条受控的 2FF 同步路径（`irq_src_i` 和复位释放）。读写响应固定为 **2 个 aclk 周期**，同沿读写按 **read-after-write** 定义。

成功标准：S0-S8 全流程可签核，回归、覆盖、形式、lint、综合都有可复现证据；新任务不需要手工修哈希或补 gate。

## 2. 类型与路由

- 类型：`greenfield`
- 路由：主链 S0 → S1 → G1 → S2 → S3 → G2 → S4 → G3 → S5 → S6 → S7 → S8 → ACCEPT
- 是否复用已有任务：否（`inherits: []`）

## 3. 范围

- In scope：
  - AXI4-Lite slave，32-bit 数据，12-bit 字节地址（4 KB 空间）
  - 8 个 32-bit 寄存器：3 RO、4 RW、1 W1C
  - 独立 AW/W/B 与 AR/R 通道；1 写 + 1 读可并发，同通道 1 个未完成事务
  - **Level-sensitive** 4-bit 中断源 `irq_src_i`，内部 2FF 同步、复位后 armed、粘滞状态、使能、W1C 清除、组合 `irq_o`
  - 内部 2FF reset synchronizer：`aresetn` 异步置位、同步释放
  - 字节选通、非对齐/未映射地址 `DECERR`、写 RO `SLVERR`
  - **固定 2-cycle 读写响应**；AR 沿的写对本次读可见（read-after-write）
  - 通道稳定性、无组合 VALID/READY 依赖
- Out of scope：
  - AXI4 突发、ID、QoS、Region、多 outstanding
  - 多时钟设计；除 `irq_src_i` 和复位释放这两个 2FF 同步器之外的 CDC
  - AXI clock converter、异步桥、低功耗、DFT、STA
  - 软件驱动、总线矩阵、DMA

## 4. 设计文档语言

用户回答：`zh-CN`。工作流文档、代码、标识符、日志和 gate 审核报告保持 English。

## 5. 约束

- 时钟：单时钟 `aclk`
- 复位：`aresetn` 异步置位；内部 2FF reset synchronizer 同步释放；内部复位期间 `awready/wready/arready=0`
- 异步输入：`irq_src_i[3:0]` 是唯一异步数据输入；2FF + 第二级边沿检测；复位后先看到 low 才 armed
- 响应：写副作用在较晚 AW/W 握手沿 T；BVALID 在 T+2；读地址在 AR 沿 T 采样，读数据在 T+1 采样，RVALID 在 T+2；约 3 cycles/事务/通道
- 同沿顺序：T 的写对 T+1 读数据可见；T+1 的写与读采样同沿，按 pre-edge 旧值
- 接口：扁平 AXI4-Lite 端口；无 SystemVerilog interface/modport
- 工艺/频率/面积：不设硬目标；以 lint、综合和形式可复现为准
- 工具链：OSS CAD Suite（Verilator、Yosys、SBY）
- 算力：4 核 / 3 GB

## 6. DoD

- S4 的每个 must-pass requirement 在回归、formal、coverage 或分析中有证据
- `irq_src_i` 2FF 同步、复位后 armed、同沿 set-wins、复位释放行为在仿真和 formal 中有证据
- 内部 reset synchronizer、内部复位期间 READY=0、事务中途复位中止在仿真和 formal 中有证据
- 2-cycle 读写响应、read-after-write、约 3 cycles/事务在仿真和 formal 中有证据
- 固定 seed 的全量回归 0 失败、0 超时、0 未豁免 skip
- 功能覆盖与交叉覆盖目标闭合，缺口有书面 waiver
- lint 0 error；综合无 latch、多驱、悬空
- 关键 AXI 稳定性/响应正确性/中断属性形式通过
- ACCEPT 由人批准；交付包自包含且 `SHA256SUMS` 校验通过

## 7. 关键冻结决策

- 1 写 + 1 读可并发；同通道 1 outstanding
- 固定 2-cycle 响应；AW/W 完全独立；B/R 无顺序保证；约 3 cycles/事务/通道
- 同沿读写：read-after-write（AR 沿 T 的写可见；T+1 的写按 pre-edge）
- `irq_src_i` level-sensitive；2FF + 第二级边沿检测；复位后先 low 再 armed
- W1C 只由 byte lane 0 控制；同沿 set-wins；屏蔽期间状态仍置位
- `irq_o` 组合输出；`STATUS[1]` 为当前 `irq_o`
- 内部 2FF reset synchronizer；内部复位期间 READY=0；事务中途复位立即中止
- 错误策略：非对齐/未映射 `DECERR` 优先；RO 写 `SLVERR`；错误读 `RDATA=0`
- 常量：`ID=0x4158494C`、`VERSION=0x00010000`

## 8. 第一个阻塞未知

无。S1 已按上述决策冻结；若实现阶段发现 2-cycle 流水、read-after-write 或 2FF 同步行为需要改变，必须回到 G1。
