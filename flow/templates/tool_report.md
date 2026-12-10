# 工具报告：TASK_ID

## 1. 工具版本

| 工具 | 版本 | 路径 |
|---|---|---|
| verilator | | |
| iverilog | | |
| yosys | | |
| sby | | |
| cocotb | | |
| python | | |

## 2. 命令与结果

| 项 | 命令 | 退出码 | 结果 | 日志 |
|---|---|---|---:|---|
| lint | | | | |
| synth | | | | |
| formal | | | | |
| smoke | | | | |
| full | | | | |
| coverage | | | | |

## 3. Lint

错误数、警告数、逐条 waiver 理由。

## 4. 综合

latch / multi-driver / undriven / 组合环检查，FF/cell 统计。

## 5. Formal

每个 property 的 mode/depth/engine/结果；bounded 的原因。

## 6. 覆盖

functional/cross/code 的数字和缺口。

## 7. 回归

smoke/full 的 seeds、pass/fail/timeout/skip、wall time。

## 8. 兼容性

Icarus 或其他工具的尝试与结果；未运行要写明原因。
