# AXI_LITE_REGFILE 交付视图

本目录是 `AXI_LITE_REGFILE` 的可交付视图，冻结自 `flow/tasks/AXI_LITE_REGFILE/`
的已评审产物。G1/G2/G3 已由人批准；**ACCEPT 仍为 pending，必须由人批准**。本目录
的 `SHA256SUMS` 覆盖除自身外的所有文件，复制过程中未修改任何源文件。

## 1. 目录内容

| 路径 | 内容 |
|---|---|
| `rtl/` | 5 个可综合 SystemVerilog 文件的扁平副本 |
| `S5_rtl/rtl/core/` | 与 S5 manifest 一致的原始路径副本，供未修改的 S6 Makefile 使用 |
| `tb/` | cocotb TB、driver、scoreboard、coverage model、bound SVA checker 的扁平副本 |
| `S6_tb/tb/` | 与 S6 manifest 一致的原始路径副本 |
| `sim/Makefile`、`S6_tb/sim/` | smoke/full/coverage Makefile、固定 seed 文件、汇总脚本 |
| `formal/`、`S6_tb/formal/` | 30 个 FP 的 `.sby`、formal harness、生成器、review 文档 |
| `S1_spec/model.py` | S1 事务级参考模型（scoreboard oracle） |
| `regmap.yaml` | 冻结的寄存器映射 |
| `SHA256SUMS` | 本目录所有文件的 SHA-256 |

`S5_rtl/`、`S6_tb/`、`S1_spec/` 保持 flow 任务树的相对路径，因此
`S6_tb/sim/Makefile` 中的 `../../S5_rtl/rtl/core`、`../tb`、`../../S1_spec`
无需修改即可解析。`rtl/`、`tb/`、`sim/`、`formal/` 是便于阅读的扁平副本；
真正可运行的入口是 `S6_tb/sim` 和 `S6_tb/formal`。

## 2. 冻结版本与哈希

RTL 源文件（同时位于 `rtl/` 和 `S5_rtl/rtl/core/`）：

| 文件 | SHA-256 |
|---|---|
| `sync2_ff.sv` | `0ba66f80a3554821dfa63ae218912fd71ee05bf8450b72d6a23c4586f3f849aa` |
| `reset_sync.sv` | `c413f124c65ea77bbadb897993d1ad18718632276dce4698d9c6b8f7672c8a66` |
| `axi_lite_slave.sv` | `2ac543791ff64acdac81004062e971f61ad474df6f8b0e0df0378fb8a36104eb` |
| `reg_block.sv` | `92b42ac5249f0f1664ba775751b6b75feb3b3c13f8d8ace8543b2845eea3f972` |
| `axi_lite_regfile.sv` | `13d54c5653dc01f2f3a8fc1be5964dd149c8cc998bc65b55ef844eb133bdc948` |

交付构建后请执行：

```bash
cd deliver/AXI_LITE_REGFILE
sha256sum -c SHA256SUMS
```

全部条目必须为 `OK`。任何 `FAILED` 都表示交付视图与签核版本不一致。

## 3. 工具版本

| 工具 | 版本 |
|---|---|
| Verilator | 5.055 devel rev v5.054-573-g822dc1e5a (mod) |
| Yosys | 0.71+218 (git sha1 6291ebf7e) |
| SymbiYosys (sby) | v0.71-7-gb21f778 |
| Icarus Verilog | 12.0 (stable) |
| Python | 3.12.3 |
| GNU Make | 4.3 |

Verilator 是权威签核仿真器。可选的 Icarus smoke 已尝试，但运行超过 2 小时后超时并被
orchestrator 终止；未产生输出（`icarus.log` 为空、无 `icarus_smoke.out`），Icarus
**不是** must-pass 项，也不作为任何证据；未重启 Icarus。Icarus 版本仅作为工具记录保留。

## 4. 运行 smoke / full regression

在仓库根目录执行（`scripts/env.sh` 会把 OSS CAD Suite 和项目 venv 放入 PATH）：

```bash
source scripts/env.sh
make -C deliver/AXI_LITE_REGFILE/S6_tb/sim smoke
make -C deliver/AXI_LITE_REGFILE/S6_tb/sim full
```

预期结果：

- smoke：seed 1，40/40 directed tests PASS，72 个 elaborated assertion checks、0 failures；
- full：40 directed + 120 个固定 seed（1001..1120，每个 5 个 random/stress test）
  = 640/640 PASS，0 failed / 0 timeout / 0 skipped；
- full 的 functional coverage 为 153/154（唯一缺口 VC-029，见第 7 节），
  cross coverage 为 102/102；
- 失败时 Makefile 会保留 seed、log、XML、波形到 `S6_tb/artifacts/`；不要删除
  test、seed 或缩小随机范围来让结果变绿。

单独复现某个场景：

```bash
make -C deliver/AXI_LITE_REGFILE/S6_tb/sim run SEED=1001 MODULE=test_axi_lite_random \
  TEST='test_vs_011|test_vs_015|test_vs_016|test_vs_034|test_vs_040'
```

## 5. 运行 formal

```bash
source scripts/env.sh
cd deliver/AXI_LITE_REGFILE/S6_tb/formal
python3 run_formal.py --all
```

30 个 FP 的 mode/depth/engine 与 `S4_vplan/formal.yaml` 一致；每个 proof 的权威证据
是 `FP-xxx.log`，`formal_summary.log` 只是聚合索引。S8 复跑结果：30/30 PASS，
0 fail/timeout/error，总 wall 25.9 s，单 proof 均 < 120 s。注意
`FP-016/FP-017/FP-029` 是 `bmc depth 12`，属于有界证明，不是无界 prove。

## 6. 集成说明

### 6.1 接口与时钟/复位

- 唯一时钟 `aclk`；`aresetn` 低有效、异步置位，内部 `rst_n` 由 2FF reset
  synchronizer 在 2 个 `aclk` 边沿后同步释放。
- AXI4-Lite：12 位字节地址、32 位数据、4 位 `wstrb`；无 ID/burst/QoS/Region。
- `irq_src_i[3:0]` 是唯一异步数据输入，经 `irq_src_i -> ff1 -> ff2` 2FF 同步后使用；
  `ff2` 与 `ff2_q` 比较产生同步 0→1 边沿。除该路径和复位释放 2FF 外无 CDC。
- `awprot`/`arprot` 被忽略，不产生访问检查或错误响应。

### 6.2 AXI 时序

- 写：AW/W 较晚握手沿 T 产生寄存器副作用；`bvalid` 在 T+2 为 1；B 握手后
  同通道下一请求不早于 T+3；`bresp` 在 `bvalid=1` 且 `bready=0` 时保持稳定。
- 读：AR 握手沿 T 采样地址；数据在 T+1 采样；`rvalid` 在 T+2 为 1；R 握手后
  下一请求不早于 T+3；`rdata`/`rresp` 在反压期间稳定。
- 同沿读写为 read-after-write at the AR edge：T 的写/W1C/IRQ set 对 T+1 数据
  采样可见；T+1 的更新为 pre-edge，读返回旧值。
- 1W+1R 可并发；同通道最多 1 outstanding；无额外等待状态。

### 6.3 寄存器与中断

| Offset | 寄存器 | 访问 | 说明 |
|---:|---|---|---|
| `0x000` | `ID` | RO | `0x4158_494C` |
| `0x004` | `SCRATCH` | RW | 32 位，按 `wstrb` 逐字节更新 |
| `0x008` | `CTRL` | RW | bit0 `ENABLE`，仅状态位，不门控任何功能 |
| `0x00C` | `STATUS` | RO | bit0=`CTRL.ENABLE`，bit1=`irq_o` |
| `0x010` | `IRQ_STATUS` | W1C | 4 位粘滞，写 1 清除，不能置位 |
| `0x014` | `IRQ_ENABLE` | RW | 4 位使能，只屏蔽 `irq_o` |
| `0x018` | `SCRATCH2` | RW | 32 位，按 `wstrb` 逐字节更新 |
| `0x01C` | `VERSION` | RO | `0x0001_0000` |

- 8 个 word offset 之外的对齐地址、以及任何非对齐地址返回 `DECERR`，读数据 0，
  写无副作用；RO 写返回 `SLVERR`；地址错误优先于 RO 写错误。
- `irq_o = |(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])`，组合输出。
- 复位后每 bit 独立 unarmed；`arm_count` 前两个沿只递增，第三个沿起 current `ff2`
  为低的 bit 才 armed；高穿复位的 bit 只阻止该 bit。已 armed 时 raw high 到
  status set 为 3 个 `aclk` 边沿（见第 7 节）。
- 同沿同步 set 优先于 W1C clear；masked 时 status 仍置位，只有 `irq_o` 被屏蔽。

### 6.4 不支持/不建议的用法

- 不支持 AXI4 burst、ID、QoS、Region、多 outstanding、多时钟、异步桥、异步 FIFO。
- 不提供 STA/DFT/低功耗/硅后验证结论；`aclk` 频率没有硬目标。
- `irq_src_i` 按 level-sensitive 使用，不保证亚周期脉冲；外部必须保持至少一个
  `aclk` 采样窗口。
- 不要在 `IRQ_STATUS` 清除后仍保持源高时期望重新置位；必须先回低再出现新的同步
  0→1。

## 7. VC-029 waiver 条件（必须由人批准）

`VC-029 sync_latency_2_samples` 在 full regression 中未命中，functional coverage
为 153/154。原因是已批准的 2FF + 第二级边沿检测结构下，raw high 到 `IRQ_STATUS`
置位最少需要 3 个 `aclk` 边沿：

1. 沿 1：`ff1<=1`，`ff2=0`，无边沿；
2. 沿 2：`ff2<=1`，`ff2_q=0`，无边沿；
3. 沿 3：`ff2_q<=1`，`ff2 & ~ff2_q` 成立，status 置位。

两采样 bin 需要把边沿检测放在 `ff1` 或更早，F-051 明确禁止。该 waiver 仍是
**proposed, not approved**，owner 为 `tb-engineer`，review point 为 `ACCEPT`。
在人类批准前，不得把该 bin 标记为 waived/resolved，也不得修改 `VC-029` 或增加
第三级同步器。批准后请在 `S8_signoff/evidence.md` 的 waiver 表中记录批准人、
时间和理由。

## 8. 证据指针

| 证据 | 路径 |
|---|---|
| 签核报告 / 证据索引 / 工具报告 | `flow/tasks/AXI_LITE_REGFILE/S8_signoff/{signoff.md,evidence.md,tool_report.md}` |
| S8 独立 rerun | `flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/` |
| S1 spec / regmap / model | `flow/tasks/AXI_LITE_REGFILE/S1_spec/` |
| S4 vplan / coverage / formal / signoff | `flow/tasks/AXI_LITE_REGFILE/S4_vplan/` |
| S5 RTL / S6 TB / S7 triage | `flow/tasks/AXI_LITE_REGFILE/{S5_rtl,S6_tb,S7_debug}/` |
| Gate 审核报告 | `flow/tasks/AXI_LITE_REGFILE/reviews/G{1,2,3}-review.md` |

本交付视图不复制大型仿真日志、sby work directory 和 `__pycache__`；这些证据保留在
`flow/tasks/AXI_LITE_REGFILE/S6_tb/` 与 `S8_signoff/evidence/`。
