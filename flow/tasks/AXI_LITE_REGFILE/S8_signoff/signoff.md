# AXI_LITE_REGFILE 签核报告（S8）

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S8_signoff` |
| Gate | `ACCEPT` |
| Owner | `signoff-auditor` |
| 文档语言 | 简体中文（`doc_language.design: zh-CN`） |
| 结论 | **CONDITIONAL PASS — 技术检查完成，ACCEPT 待人工批准** |

## 1. 范围与交付物

本任务交付一个 AXI4-Lite 从端寄存器文件：8 个 32 位寄存器（3 RO / 4 RW / 1 W1C）、
12 位字节地址、32 位数据、4 位字节选通、独立 AW/W/B 与 AR/R 通道、1W+1R 并发、
固定 2-cycle 读写响应、read-after-write at the AR edge、DECERR/SLVERR 响应、
4 位 level-sensitive 粘滞中断（2FF 同步、复位后 per-bit arming、W1C、使能掩码、
组合 `irq_o`），以及异步置位/2FF 同步释放的内部复位。

交付视图：`deliver/AXI_LITE_REGFILE/`，包含 RTL、TB、sim Makefile、固定 seed、
formal harness、`regmap.yaml`、`S1_spec/model.py`、集成说明 `README.md` 和
`SHA256SUMS`。`SHA256SUMS` 共 136 条，`sha256sum -c` 全部 `OK`。

## 2. Gate 历史

| Gate | Stage | 状态 | 批准人 | 时间 | 哈希核对 |
|---|---|---|---|---|---|
| G1 | S1_spec | approved | AXI_LITE G1 reviewer | 2026-12-11T02:15:47+00:00 | manifest `780e7ed4…` / review `10717d32…` MATCH |
| G2 | S3_microarch | approved | AXI_LITE G2 reviewer | 2026-12-11T04:10:47+00:00 | manifest `81e8bfb7…` / review `cd2a3c33…` MATCH |
| G3 | S4_vplan | approved | AXI_LITE G3 reviewer | 2026-12-11T09:45:54+00:00 | manifest `0a362c18…` / review `385f5464…` MATCH |
| ACCEPT | S8_signoff | pending | — | — | 待人工批准 |

- 顺序正确：G1 → G2 → G3 → ACCEPT；无跳序。
- G1 曾于 2026-12-10T16:25:13 批准，因 2-cycle 响应/RAW 变更在
  2026-12-11T01:33:21 重开，并以当前记录重新批准；历史记录保留。
- 未发现 self-approval；`gates.yaml` 没有 ACCEPT 的预填批准人/时间/哈希。
- 全量重算 164 个 manifest 声明哈希：**0 mismatch / 0 missing**。
- S7 记录的 S6 输入哈希全部 MATCH，S6 manifest 哈希等于 S7 记录值：S6 证据未被
  S7 的 `S6_RESULTS_DIR` 事故改变。

## 3. 回归结果

| Tier | Tests | Passed | Failed | Timeout | Skipped | Waived |
|---|---:|---:|---:|---:|---:|---:|
| Smoke（seed 1） | 40 | 40 | 0 | 0 | 0 | 0 |
| Full（directed + 1001..1120） | 640 | 640 | 0 | 0 | 0 | 0 |

- Full = 40 directed + 120 seeds × 5 random/stress tests；`VERDICT: PASS`、
  `FULL: PASS`。
- 断言：51 条 SVA statement，72 个 elaborated checks，**0 failures**。
- 45/45 `VS-xxx.log` 存在；S8 的 smoke/full 全部写入 S8-owned 目录，未覆盖 S6 结果。
- 证据：`S8_signoff/evidence/sim_smoke/`、`sim_full/`、`sim_full_stdout.log`。

## 4. 静态检查

| 项目 | 结果 |
|---|---|
| Verilator lint | 0 errors / 0 warnings |
| Yosys `check` | 0 problems（无 latch / multi-driver / undriven / comb loop） |
| FF | 199（S2 预算 201，-1.0%） |
| LUT4 | 346（S2 预算 340，+1.8%，±20% 内） |
| 时钟 | 单 `aclk`；叶子模块 `clk_i` 为同一物理时钟 |
| CDC | 2 条 2FF 路径，4 个 ASYNC_REG flop；`irq_src_i` 只进 `u_irq_sync.d_i` |
| Reset | `aresetn` 只进 `u_reset_sync.arst_ni`；`rst_n` 只由 `u_reset_sync` 驱动 |
| Top | 只有 4 个实例和连线，无 functional always |

S5 报告的 199 FF / 346 LUT4 在 S8 用同一 Yosys 流程独立复现。`synth.log` 的 ABC
“combinational”提示是纯组合子网络的常规信息，不是错误。

Verilator 是权威签核仿真器。可选的 Icarus elaboration 已尝试，但运行超过 2 小时后被
orchestrator 终止（abandoned/timed out）；`icarus.log` 为空、未产生
`icarus_smoke.out`，因此 Icarus **不是** must-pass 项，也不作为任何证据；S8 未重启
Icarus。

## 5. 覆盖率

| 项目 | 结果 | 目标 | 判定 |
|---|---:|---:|---|
| Functional | 153/154 bins | 154/154 或人批准 waiver | **OPEN（VC-029 待批）** |
| Cross | 102/102 bins | 102/102 | PASS |
| Line | 96.43%（54/56） | ≥95% | PASS |
| Toggle | 100.00%（1702/1702） | ≥85% | PASS |
| Branch | 只报告 | 无数字门禁 | 已报告 |

Functional 唯一缺口是 `VC-029 sync_latency_2_samples`。未覆盖的两行代码是
`reg_block.sv` 的 `unique case` 穷举 `default` 安全分支，不是功能空洞。

## 6. Formal

- **30/30 must-pass properties PASS**；0 FAIL、0 TIMEOUT、0 ERROR。
- 27 个 `prove` + 3 个 `bmc`（FP-016/017/029，depth 12）；mode/depth/engine 与
  `S4_vplan/formal.yaml` 一致。
- 单 proof 最大 1.17 s，总 wall 25.9 s；预算为单 proof 120 s、tier 60 min。
- 每个 FP 的 `FP-xxx.log` 是权威证据；`formal_summary.log` 只是聚合索引。
- `FP-026` reference function 独立性、`FP-009` monitor 独立性已由 S6 review 文档
  记录，S8 已读取确认。

## 7. 集成说明

### 7.1 接口与复位

- 唯一时钟 `aclk`；`aresetn` 异步置位，内部 `rst_n` 经 2FF reset synchronizer
  在 2 个 `aclk` 边沿后同步释放。复位期间 READY=0、B/R=0、载荷 0、`irq_o=0`；
  释放后空闲 READY=1。
- 23 个端口与 G1 F-001 完全一致：12 位地址、32 位数据、4 位 strobe、无
  ID/burst/QoS/Region；`awprot`/`arprot` 忽略。

### 7.2 时序

- 写：较晚 AW/W 握手沿 T 产生副作用；`bvalid` 在 T+2；B 握手后下一写不早于 T+3。
- 读：AR 沿 T 采样地址；数据在 T+1 采样；`rvalid` 在 T+2；R 握手后下一读不早于 T+3。
- 同沿读写为 read-after-write at the AR edge：T 的写/W1C/IRQ set 对 T+1 采样可见；
  T+1 的更新为 pre-edge。
- 1W+1R 并发；同通道 1 outstanding；无额外等待状态。

### 7.3 寄存器与中断

- 8 个寄存器：`ID=0x4158_494C`、`VERSION=0x0001_0000`、SCRATCH/SCRATCH2/CTRL/
  STATUS/IRQ_STATUS/IRQ_ENABLE 按 `regmap.yaml`。
- 非对齐/未映射返回 DECERR（读数据 0、无副作用）；RO 写返回 SLVERR；地址错误优先。
- `irq_o=|(IRQ_STATUS & IRQ_ENABLE)` 组合输出；masked 时 status 仍置位；同沿 set
  优先于 W1C clear；复位后 per-bit arming，高穿复位只阻止该 bit。
- 已 armed 时 raw high 到 status set 为 3 个 `aclk` 边沿（2FF + 第二级边沿检测）。

### 7.4 使用限制

- 不支持 AXI4 burst、ID、QoS、Region、多 outstanding、多时钟、异步桥、异步 FIFO。
- 不提供 STA/DFT/低功耗/硅后结论；`aclk` 无硬频率目标。
- `irq_src_i` 按 level-sensitive 使用，不保证亚周期脉冲。

## 8. Waiver（proposed，未批准）

| 字段 | 值 |
|---|---|
| ID | W-001 / S6-OQ1 |
| Coverpoint/bin | `VC-029 sync_latency_2_samples`（VF-026，F-051） |
| Owner | `tb-engineer` |
| Review point | `ACCEPT`（human） |
| Status | **proposed — not approved** |
| Rationale | 已批准的 2FF + 第二级边沿检测结构下，raw high → status set 最少 3 个 `aclk` 边沿：沿 1 `ff1<=1`；沿 2 `ff2<=1`；沿 3 `ff2_q<=1` 且 `ff2 & ~ff2_q` 置位。2-sample bin 需要把边沿检测放在 `ff1` 或 raw 上，F-051 明确禁止，因此该 bin 在批准结构下不可达。`sync_latency_3_samples` 已由 VS-034/035/036 命中。 |
| Impact | 无功能/协议缺口；仅 functional coverage 保持 153/154。 |

S8 **没有**把该 bin 标记为 waived/resolved，也没有修改 `VC-029`、增加第三级同步器
或放松任何测试。它必须作为 ACCEPT 的一部分由人批准。

## 9. Traceability gap

vplan 的 `VF-001`/`VF-002` evidence 列表引用了两个 S6 辅助路径：

- `S6_tb/evidence/interface_check.log`
- `S6_tb/evidence/cdc_structure.log`

这两个文件在 S6 中未生成。功能证据并未缺失：`VS-001.log`（23/23 ports PASS）和
`VS-002.log`（7/7 CDC/RDC PASS）存在且 PASS；S8 另在
`S8_signoff/evidence/interface_check.log` 和 `cdc_structure.log` 重新生成了等价的
结构检查，均 PASS。S8 将这两个缺失路径标记为 **G-001/G-002**，不静默忽略；人工
ACCEPT 时需确认 S8 等价证据可接受。

## 10. 残余风险

| ID | 风险 | Owner |
|---|---|---|
| R-001 | 无 STA/时序收敛结论；只有预综合估算 | `signoff-auditor` |
| R-002 | 无硅后/DFT/低功耗验证 | `signoff-auditor` |
| R-003 | 不支持 burst/ID/QoS/Region/多 outstanding | `rtl-designer` |
| R-004 | FP-016/017/029 为有界 bmc depth 12 | `tb-engineer` |
| R-005 | IRQ 物理 MTBF/亚稳态不在 block 范围 | `tb-engineer` |
| R-006 | S1 model 是事务级，不是周期精确 | `tb-engineer` |
| R-007 | S6 Makefile 默认 `S6_RESULTS_DIR` 指向 S6；复跑必须显式重定向 | `signoff-auditor` |
| R-008 | VC-029 waiver 未批准 | `tb-engineer` |
| R-009 | S5/S6/S7 仍为 ready_for_review；ACCEPT 是覆盖它们的人工 gate | `rtl-orchestrator` |
| R-010 | 可选 Icarus smoke 已尝试但超时，被 orchestrator 终止；不用于签核 | `signoff-auditor` |

R-007 的已知事故：S7 初次复跑未传 `S6_RESULTS_DIR`，覆盖了 3 个 S6 覆盖文件；S7 已
逐字节恢复，S8 重算 12 个 S6 证据哈希全部 MATCH，并全部使用 S8-owned 路径复跑。

## 11. ACCEPT 条件（必须逐条确认）

**技术门槛：13 个 PASS，3 个 CONDITIONAL/OPEN（HG-003、HG-015、HG-016），没有未解释的
red check。** 以下条件满足后，ACCEPT 才可批准：

1. **批准 VC-029 waiver。** 人确认 `sync_latency_2_samples` 在批准的 2FF + 第二级
   边沿检测结构下不可达，接受 functional coverage 153/154；记录批准人、时间、理由，
   并把 S6-OQ1 标记为 resolved/waived。批准前不得声称 154/154。
2. **接受 VF-001/VF-002 证据替代。** 人确认两个 S6 辅助 log 的缺失是路径/文档缺口，
   接受 `VS-001.log`、`VS-002.log` 与 S8 `interface_check.log`、`cdc_structure.log`
   作为等价结构证据；或要求 S6 owner 在 ACCEPT 前补生成这两个文件（当前 S6 已
   ready_for_review，补文件会导致 S6 manifest/hash 变化，需要重新签核）。
3. **接受残余风险 R-001..R-010。** 特别是无 STA/DFT/硅后、无 burst/多 outstanding、
   FP-016/017/029 的有界性、model 的事务级限制、S6_RESULTS_DIR 复跑风险，以及可选
   Icarus smoke 超时且不作为证据。
4. **确认交付哈希。** 在 `deliver/AXI_LITE_REGFILE/` 执行 `sha256sum -c SHA256SUMS`，
   136 条全部 `OK`；确认 RTL/TB/regmap/model 与 S5/S6/S1 manifest 哈希一致。
5. **确认 gate 顺序与哈希。** G1/G2/G3 均 approved；S8 manifest 为
   `ready_for_review`、0 open questions、0 blockers；ACCEPT review 报告不含
   `**FAIL**`，且 gate 记录 S8 manifest 与 `reviews/ACCEPT-review.md` 的最终哈希。

## 12. 人工批准命令

ACCEPT 只能由人执行。先由人或 `gate-reviewer` 生成 review 报告（agent 不运行
`rtlctl review`），再执行：

```bash
cd /data/opencode/rtl-agent

# 1) Human / gate-reviewer generates the ACCEPT review (do this first)
python3 -m rtlctl review AXI_LITE_REGFILE ACCEPT
#    -> reviews/ACCEPT-review.md; must not contain **FAIL**

# 2) Human approves ACCEPT with the review report and waiver decision
python3 -m rtlctl gate AXI_LITE_REGFILE ACCEPT \
  --by "<human reviewer>" \
  --review-report flow/tasks/AXI_LITE_REGFILE/reviews/ACCEPT-review.md \
  --note "Approve VC-029 sync_latency_2_samples waiver (2FF + 2nd-stage edge detect, 3-edge minimum; functional 153/154); accept S8 interface_check/cdc_structure as equivalent to the missing S6 auxiliary logs; accept residual risks R-001..R-010 (no STA/DFT/silicon, no bursts/multi-outstanding, bounded FP-016/017/029, transaction-level model, S6_RESULTS_DIR rerun hazard, optional Icarus smoke timed out and is not evidence)."
```

S8 不运行 `rtlctl gate`，也不预填 `approved_by`/`approved_at`。ACCEPT 批准后，
`gates.yaml` 的 ACCEPT 记录应引用本报告的 S8 manifest 哈希和 ACCEPT review 哈希。

## 13. 签核结论

`AXI_LITE_REGFILE` 的 RTL、TB、回归、覆盖率、formal、lint、synth、CDC/RDC、
traceability 和交付视图均已完成独立复核；13 个 hard gate 为 PASS，3 个为
CONDITIONAL/OPEN（VC-029 proposed waiver、VF-001/VF-002 辅助路径 gap）。**当前状态是
ready_for_review，不是 approved；ACCEPT 需要人按第 11 节条件批准。**
