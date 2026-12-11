# AXI_LITE_REGFILE S8 工具报告

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S8_signoff` |
| Owner | `signoff-auditor` |
| 生成时间 | 2026-12-11（UTC） |
| 结论 | 技术检查全部完成；ACCEPT 待人工批准 |

本报告只记录 S8 实际执行的命令、退出码和输出摘要。S8 证据写入
`flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/`；S6/S7 证据未被修改。

## 1. 工具版本

命令：`python3 -m rtlctl toolcheck`（log：`evidence/toolcheck.log`，exit 0）

| 工具 | 版本 | 路径 |
|---|---|---|
| Verilator | 5.055 devel rev v5.054-573-g822dc1e5a (mod) | `/data/opencode/tools/oss-cad-suite/bin/verilator` |
| Icarus Verilog | 12.0 (stable) | `/usr/bin/iverilog` |
| Yosys | 0.71+218 (git sha1 6291ebf7e) | `/data/opencode/tools/oss-cad-suite/bin/yosys` |
| SymbiYosys (sby) | v0.71-7-gb21f778 | `/data/opencode/tools/oss-cad-suite/bin/sby` |
| Python | 3.12.3 | `/usr/bin/python3` |
| GNU Make | 4.3 | `/usr/bin/make` |
| git | 2.43.0 | `/usr/bin/git` |

## 2. 命令与退出码

| # | 命令（S8 实际执行） | 退出码 | 输出 |
|---|---|---|---|
| 1 | `python3 -m rtlctl lint AXI_LITE_REGFILE --top axi_lite_regfile > evidence/lint.log 2>&1` | 0 | 0 errors / 0 warnings |
| 2 | `python3 -m rtlctl synth AXI_LITE_REGFILE --top axi_lite_regfile > evidence/synth.log 2>&1` | 0 | check 0 problems；199 FF / 548 cells |
| 3 | `make -C .../S8_signoff/evidence lut4` | 0 | `dffunmap -ce-only; abc -lut 4`：346 `$lut` / 199 `$_DFF_PN0_` |
| 4 | `make -C .../S8_signoff/evidence structure` | 0 | 23/23 ports；7/7 CDC checks PASS |
| 5 | `make -C .../S8_signoff/evidence hash-audit` | 0 | 164 hash rows，0 mismatch；gate/review hashes match |
| 6 | `make -C .../S8_signoff/evidence traceability` | 0 | 57/57 F、31/31 VF、45 VS、30 FP；2 个辅助路径 gap |
| 7 | `make -C .../S8_signoff/evidence model-selftest` | 0 | `PASS` |
| 8 | `scripts/tb_make.sh AXI_LITE_REGFILE smoke RESULTS_DIR=<S8>/sim_smoke S6_RESULTS_DIR=<S8>/sim_smoke ARTIFACTS_DIR=<S8>/artifacts SIM_BUILD=<S8>/sim_build_smoke` | 0 | 40/40 tests；72 checks，0 assertion failures |
| 9 | `scripts/tb_make.sh AXI_LITE_REGFILE full RESULTS_DIR=<S8>/sim_full S6_RESULTS_DIR=<S8>/sim_full ARTIFACTS_DIR=<S8>/artifacts SIM_BUILD=<S8>/sim_build_full` | 0 | 640/640；0 fail/timeout/skip |
| 10 | `make -C .../S8_signoff/evidence prepare-formal` | 0 | 30 个 sby 复制到 S8，mode/depth/engine 匹配 S4 |
| 11 | `make -C .../S8_signoff/evidence formal-rerun` | 0 | 30/30 PASS，wall 25.9 s |
| 12 | `make -C .../S8_signoff/evidence formal-audit` | 0 | 30/30 per-FP PASS；0 failures |
| 13 | `make -C .../S8_signoff/evidence regression-audit` | 0 | counts/PASS lines/assertions/45 VS logs 全部 PASS |
| 14 | `make -C .../S8_signoff/evidence coverage-rerun` | 0 | 121 runs；line 96.43% / toggle 100% |
| 15 | `make -C .../S8_signoff/evidence coverage-audit` | 0 | functional 153/154，cross 102/102，line 96.43%，toggle 100% |
| 16 | `make -C .../S8_signoff/evidence delivery` | 0 | 135 files copied；`sha256sum -c` 136 entries 全部 OK |
| 17 | `python3 -m rtlctl validate AXI_LITE_REGFILE` | 0 | `AXI_LITE_REGFILE: contract valid` |
| 18 | `python3 -m rtlctl stage AXI_LITE_REGFILE S8_signoff --set ready_for_review` | 0 | `ready_for_review` |

说明：

- `rtlctl lint` 使用 `verilator --lint-only -Wall -Wno-fatal`。本设计的实际输出没有
  `%Warning`/`%Error` 行；`-Wno-fatal` 只是工具包装的固定参数，不构成设计 waiver。
- `rtlctl synth` 的 `synth` 流程包含 `check`，输出 `Found and reported 0 problems`；
  没有 latch、multi-driver、undriven 或 combinational loop。
- LUT4 计数使用 S5 记录的同一流程（`dffunmap -ce-only` 后再 `abc -lut 4`），
  使能 mux 被展开，得到 346；直接 `abc -lut 4` 的 220 不可与 340 LUT4 预算直接比较。
- 可选的 Icarus elaboration 已尝试（`make icarus`），但进程运行超过 2 小时后被
  orchestrator 终止（abandoned/timed out）；`icarus.log` 为空，未产生
  `icarus_smoke.out`。Icarus **不是** must-pass 签核项，本签核不使用 Icarus 结果；
  Verilator 是权威签核仿真器。未重启 Icarus。Icarus 可用版本仅作为工具记录保留在
  `toolcheck.log`。
- 代码行/翻转覆盖已由 S8 的 `coverage` 目标独立复跑（121 个 run），结果与 S6 一致：
  line 96.43%（54/56）、toggle 100.00%（1702/1702）。

## 3. Lint 摘要

log：`evidence/lint.log`

```
status: pass (exit 0)
Verilator 5.055 devel rev v5.054-573-g822dc1e5a (mod)
```

- errors：0；warnings：0。
- 无 LATCH/MULTIDRIVEN/UNDRIVEN/WIDTH/CASEINCOMPLETE/BLKSEQ/COMBDLY 告警。
- 仅有的源内 `UNUSEDSIGNAL` pragma 是 S5 文档化的 `awprot`/`arprot`、`rd_ready`、
  `rd_valid` sink；没有全局 `-Wno-*`。

## 4. 综合摘要

log：`evidence/synth.log`、`evidence/synth_lut4.log`

| 项目 | 结果 | 预算/判定 |
|---|---:|---|
| Yosys `check` | 0 problems | 无 latch / multi-driver / undriven / comb loop |
| 触发器 | 199（173 `$_DFFE_PN0P_` + 2 `$_DFFE_PN0N_` + 24 `$_DFF_PN0_`） | S2 201 FF；偏差 -1.0%，在 ±20% 内 |
| LUT4 | 346 `$lut`（`dffunmap -ce-only` 后） | S2 340 LUT4；偏差 +1.8%，在 ±20%（272..408）内 |
| 总 cell | 548（generic）/ 545（mapped） | 无异常膨胀 |
| 时钟域 | 综合报告只有 `aclk`/叶子 `clk_i`；无第二时钟 | 单时钟 |

Yosys/ABC 的 “The network is combinational” 是 ABC 对纯组合子网络的常规提示，不是
lint/synth 错误；`check` 仍报告 0 problems。

## 5. Formal 摘要

log：`evidence/formal_rerun.log`、`evidence/formal/formal_summary.log`、
`evidence/formal/FP-001.log` … `FP-030.log`、`evidence/formal_audit.log`

- 30/30 PASS；0 FAIL、0 TIMEOUT、0 ERROR；总 wall **25.9 s**（预算 60 min）。
- 单 proof 最大 1.17 s（FP-009/FP-020），远小于 120 s。
- 27 个 `prove` + 3 个 `bmc`（`FP-016`、`FP-017`、`FP-029`，depth 12）。
- 所有 mode/depth/engine 与 `S4_vplan/formal.yaml` 一致；S8 使用 S6 配置的
  byte-for-byte 副本，只把 `[files]` 的 RTL 相对路径改了一级以指向 S5。
- 每个 FP 的 `FP-xxx.log` 含 `DONE (PASS`；`formal_summary.log` 只是聚合索引。

## 6. 回归与覆盖率摘要

| 项目 | 结果 | 证据 |
|---|---|---|
| Smoke | 40/40 tests PASS；72 checks，0 assertion failures | `evidence/sim_smoke/smoke.log`、`smoke_summary.log` |
| Full | 640/640 tests PASS；0 failed / 0 timeout / 0 skipped / 0 waived | `evidence/sim_full/regression_counts.yaml`、`full_summary.log`、`sim_full_stdout.log` |
| Directed | 40/40 | `evidence/sim_full/full_directed.log` |
| Random seeds | 120/120（1001..1120），每个 5 tests | `evidence/sim_full/full_seeds.log` |
| Assertions | 51 statements / 72 elaborated checks，0 failures | `evidence/sim_full/assertions.log` |
| Functional coverage | 153/154 bins；唯一缺口 `VC-029 sync_latency_2_samples` | `evidence/sim_full/coverage_functional.txt` |
| Cross coverage | 102/102 bins | `evidence/sim_full/coverage_cross.txt` |
| Code line | 96.43%（54/56），PASS ≥95% | S8 `evidence/sim_cov/coverage_code_summary.txt` |
| Code toggle | 100.00%（1702/1702），PASS ≥85% | 同上 |
| Code coverage rerun | 121/121 runs PASS | `evidence/coverage_rerun.log` |
| 覆盖合并 | 121 runs，349395 sampled cycles，38 reset cycles | `evidence/sim_full/coverage_summary.log` |

两条未覆盖行是 `reg_block.sv` 的 `unique case` 穷举 `default` 安全分支
（read mux 与 write case），不是功能空洞；见 S6 annotated source。

## 7. 模型与结构检查

- `python3 S1_spec/model.py`：`AXI_LITE_REGFILE S1 model self-test: PASS`，exit 0；
  S1 自带 evidence log 的 SHA-256 在运行前后均为
  `00cf879c4e791ac362850f88770852e77df1b0410b35c950edda158dc3099a9c`（未改变）。
- S8 `interface_check.log`：23/23 ports、方向/位宽匹配 F-001；无 AXI4 ID/burst/QoS/
  Region 端口。
- S8 `cdc_structure.log`：单 `aclk`、top wiring-only、四个批准实例、`irq_src_i`
  只到 `u_irq_sync.d_i`、`aresetn` 只到 `u_reset_sync.arst_ni`、`rst_n` 只由
  `u_reset_sync` 驱动、两条 2FF 链路级间无组合逻辑、共 4 个 ASYNC_REG flop。

## 8. 交付检查

- `evidence/build_delivery.py` 复制 135 个文件，逐文件比较源/目标 SHA-256；
  未编辑任何源文件。
- `deliver/AXI_LITE_REGFILE/SHA256SUMS` 共 136 条；`sha256sum -c` 全部 `OK`
  （log：`evidence/delivery_check.log`）。
- 交付目录包含 `rtl/`、`tb/`、`sim/Makefile`、`seeds_*`、`S6_tb/formal/` 与
  `formal/`、`S1_spec/model.py`、`regmap.yaml`、`README.md`。
