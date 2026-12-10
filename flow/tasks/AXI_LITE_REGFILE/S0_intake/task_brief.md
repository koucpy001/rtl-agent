# S0 任务简报：AXI_LITE_REGFILE

## 1. 请求

实现一个可综合的 AXI4-Lite 从端寄存器文件，作为 v0.2 工作流的独立验证样本。目标是覆盖 AXI4-Lite 五通道握手、寄存器读写、字节选通、W1C、错误响应和粘滞中断，不依赖 SPI_MASTER 或任何既有任务文件。

成功标准：S0-S8 全流程可签核，回归、覆盖、形式、lint、综合都有可复现证据；新任务不需要手工修哈希或补 gate。

## 2. 类型与路由

- 类型：`greenfield`
- 路由：主链 S0 → S1 → G1 → S2 → S3 → G2 → S4 → G3 → S5 → S6 → S7 → S8 → ACCEPT
- 是否复用已有任务：否（`inherits: []`）

## 3. 范围

- In scope：
  - AXI4-Lite slave，32-bit 数据，12-bit 字节地址（4 KB 空间）
  - 8 个 32-bit 寄存器：3 RO、4 RW、1 W1C
  - 独立 AW/W/B 与 AR/R 通道，单 outstanding
  - 4-bit 粘滞中断源、使能、W1C 清除、`irq_o`
  - 字节选通、非对齐/未映射地址错误响应、写 RO 返回 SLVERR
  - 复位值、通道稳定性、无组合 VALID/READY 依赖
- Out of scope：
  - AXI4 突发、ID、QoS、Region、多 outstanding
  - 多时钟/CDC、低功耗、DFT、STA
  - 软件驱动、总线矩阵、DMA

## 4. 设计文档语言

用户回答：`zh-CN`。工作流文档、代码、标识符、日志和 gate 审核报告保持 English。

## 5. 约束

- 时钟：单时钟 `aclk`；复位 `aresetn`，异步置位、同步释放由外部保证
- 接口：扁平 AXI4-Lite 端口；无 SystemVerilog interface/modport
- 工艺/频率/面积：不设硬目标；以 lint、综合和形式可复现为准
- 工具链：OSS CAD Suite（Verilator、Yosys、SBY）
- 算力：4 核 / 3 GB

## 6. DoD

- S4 的每个 must-pass requirement 在回归、formal、coverage 或分析中有证据
- 固定 seed 的全量回归 0 失败、0 超时、0 未豁免 skip
- 功能覆盖与交叉覆盖目标闭合，缺口有书面 waiver
- lint 0 error；综合无 latch、多驱、悬空
- 关键 AXI 稳定性/响应正确性/中断属性形式通过
- ACCEPT 由人批准；交付包自包含且 `SHA256SUMS` 校验通过

## 7. 第一个阻塞未知

无。寄存器语义按本简报冻结；若 S1 发现地址映射或错误响应需要改变，写入 open question 并在 G1 前解决。
