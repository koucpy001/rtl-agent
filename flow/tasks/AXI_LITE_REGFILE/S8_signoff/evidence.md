# AXI_LITE_REGFILE S8 证据索引

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S8_signoff` |
| Gate | `ACCEPT` |
| Owner | `signoff-auditor` |
| 生成时间 | 2026-12-11（UTC） |
| 结论 | 技术检查完成；1 个 proposed waiver + 2 个辅助证据路径 gap 需人工在 ACCEPT 决策 |

本索引中的每个结论都有命令、文件或哈希支撑。S8 只写
`flow/tasks/AXI_LITE_REGFILE/S8_signoff/**` 和 `deliver/AXI_LITE_REGFILE/**`；
S1-S7、`task.yaml`、`gates.yaml`、`reviews/` 未被编辑。

## 1. Gate 与哈希审计

### 1.1 Gate 历史

| Gate | Stage | 状态 | 批准人 | 批准时间 | Manifest SHA-256 | Review SHA-256 |
|---|---|---|---|---|---|---|
| G1 | S1_spec | approved | AXI_LITE G1 reviewer | 2026-12-11T02:15:47+00:00 | `780e7ed40654fcd237ee467a22b83bb1b10e545a1652c86622dc934efbd0e67a` | `10717d32ce8ca5807a3757c328051c9df633e0d77f71139533b20e24b5c5cc68` |
| G2 | S3_microarch | approved | AXI_LITE G2 reviewer | 2026-12-11T04:10:47+00:00 | `81e8bfb7b44559266be6eff59736e9b8ca0a5fd3b972d7d2172bc76e2658b25d` | `cd2a3c33c2b5b812db3ab140630063c864192381e1de481c0d0f60cdc67103e1` |
| G3 | S4_vplan | approved | AXI_LITE G3 reviewer | 2026-12-11T09:45:54+00:00 | `0a362c18f615d90d8b099af1036a878b04538bc3caa1e911a25211f78575d95d` | `385f5464e9738c7c34ebcefb80ef9ed630d254d79fd045e9238fc4b2d483e65d` |
| ACCEPT | S8_signoff | **pending** | - | - | - | - |

- 顺序检查：G1 → G2 → G3 均 approved，ACCEPT 仍 pending；无跳序。
- 自批准检查：批准人不等于 stage owner（`spec-modeler` / `microarchitect` /
  `verif-planner`）；未发现 self-approval。
- 当前 S1/S3/S4 manifest 和 `reviews/G{1,2,3}-review.md` 的 SHA-256 与
  `gates.yaml` 记录逐项 MATCH。
- G1 曾于 2026-12-10T16:25:13 批准，后因 2-cycle 响应/RAW 变更在
  2026-12-11T01:33:21 重开，并以当前 02:15:47 记录重新批准；历史记录保留在
  `gates.yaml.previous_approvals`。
- 人工批准 ACCEPT 时必须让 gate 重新计算 S8 manifest 和 `reviews/ACCEPT-review.md`
  的哈希；S8 不预填 `gates.yaml`。

### 1.2 全量 manifest 哈希审计

命令：`make -C flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence hash-audit`
（log：`evidence/hash_audit.log`、`evidence/hash_audit.json`，exit 0）

| Stage | Inputs 匹配 | Outputs 匹配 | 目录/no-hash | 结果 |
|---|---:|---:|---:|---|
| S0_intake | 0/0 | 1/1 | 0 | PASS |
| S1_spec | 2/2 | 4/4 | 0 | PASS |
| S2_arch | 5/5 | 2/2 | 0 | PASS |
| S3_microarch | 6/6 | 4/4 | 0 | PASS |
| S4_vplan | 19/19 | 4/4 | 0 | PASS |
| S5_rtl | 19/19 | 5/5 | 1 | PASS |
| S6_tb | 23/23 | 29/29 | 2 | PASS |
| S7_debug | 25/25 | 3/3 | 1 | PASS |

**164 个带 SHA-256 的声明全部 MATCH；0 MISMATCH；0 MISSING。**

### 1.3 S6/S7 事故复核

S7 记录了初次复跑因未传 `S6_RESULTS_DIR` 覆盖 3 个 S6 覆盖文件的 incident，并声明
已逐字节恢复。S8 逐项重算 S7 manifest 记录的所有 S6 输入哈希：

```
../S6_tb/manifest.yaml                       MATCH
../S6_tb/coverage_waivers_proposed.md        MATCH
../S6_tb/formal/formal_summary.log           MATCH
../S6_tb/sim/results/full.log                MATCH
../S6_tb/sim/results/full_summary.log        MATCH
../S6_tb/sim/results/regression_counts.yaml  MATCH
../S6_tb/sim/results/assertions.log          MATCH
../S6_tb/sim/results/coverage_functional.txt MATCH
../S6_tb/sim/results/coverage_cross.txt      MATCH
../S6_tb/sim/results/coverage_summary.log    MATCH
../S6_tb/sim/results/coverage_code_summary.txt MATCH
../S6_tb/sim/results/coverage_line_toggle.txt  MATCH
```

S6 manifest 当前哈希 `6a3363e72e0c6c9576eff0c13961f7385e873d5fa754b287cb2698a3e79386c2`
等于 S7 记录值。结论：S6 evidence 未被 S7 事故改变；S8 复跑全部写入
`S8_signoff/evidence/sim_*`，未触碰 S6 结果。

## 2. Evidence index（S8 复跑与 S6 权威证据）

| 证据 | 路径 | 说明 |
|---|---|---|
| Lint | `S8_signoff/evidence/lint.log` | exit 0；0 errors / 0 warnings |
| Synthesis | `S8_signoff/evidence/synth.log` | check 0 problems；199 FF |
| LUT4 | `S8_signoff/evidence/synth_lut4.log` | 346 `$lut` / 199 DFF |
| Smoke | `S8_signoff/evidence/sim_smoke/smoke.log` | 40/40 PASS |
| Full | `S8_signoff/evidence/sim_full/full.log` | 640/640 PASS |
| Full counts | `S8_signoff/evidence/sim_full/regression_counts.yaml` | 0 fail/timeout/skip |
| Assertions | `S8_signoff/evidence/sim_full/assertions.log` | 72 checks，0 failures |
| Functional coverage | `S8_signoff/evidence/sim_full/coverage_functional.txt` | 153/154 |
| Cross coverage | `S8_signoff/evidence/sim_full/coverage_cross.txt` | 102/102 |
| Code coverage | `S8_signoff/evidence/sim_cov/coverage_code_summary.txt` | line 96.43% / toggle 100%，S8 独立复跑 |
| Code coverage raw | `S8_signoff/evidence/sim_cov/coverage_line_toggle.txt` | S8 Verilator 原始报告 |
| Formal rerun | `S8_signoff/evidence/formal/FP-001.log` … `FP-030.log` | 30 个 per-FP 权威 log |
| Formal summary | `S8_signoff/evidence/formal/formal_summary.log` | 30/30 PASS，25.9 s |
| Formal audit | `S8_signoff/evidence/formal_audit.log` | 0 failures |
| Model selftest | `S8_signoff/evidence/model_selftest.log` | PASS |
| Icarus (optional) | `S8_signoff/evidence/icarus.log` | attempted but timed out after >2 h and was terminated; empty log; **not used as evidence** |
| Interface structure | `S8_signoff/evidence/interface_check.log` | 23/23 ports |
| CDC/RDC structure | `S8_signoff/evidence/cdc_structure.log` | 7/7 checks PASS |
| Hash audit | `S8_signoff/evidence/hash_audit.log` | 164 rows，0 mismatch |
| Traceability audit | `S8_signoff/evidence/traceability_audit.log` | 57/57 F；2 gaps |
| Delivery build | `S8_signoff/evidence/delivery_build.log`、`delivery_check.log` | 135 files；136 OK |

S6 的 45 个 `VS-xxx.log` 和 30 个 `FP-xxx.log` 全部存在；S8 的 traceability 检查
确认每个 VF 的 evidence 列表包含其引用的全部 per-item log。

## 3. F-001..F-057 → VF/VS/FP/证据

生成命令：`make -C .../S8_signoff/evidence traceability`
（log：`evidence/traceability_audit.log`；机器可读表：`evidence/traceability_table.md`）

- 57/57 F 映射到 31/31 VF；31/31 VF `must_pass: true`。
- 45/45 VS 有 `S6_tb/sim/results/VS-xxx.log`。
- 30/30 FP 有 `S6_tb/formal/FP-xxx.log`。
- 96 条 VF evidence 链接；其中 94 条存在，2 条为缺失的 S6 辅助 log（见第 9 节）。

下表路径前缀：`sim/results/` = `flow/tasks/AXI_LITE_REGFILE/S6_tb/sim/results/`；
`formal/` = `flow/tasks/AXI_LITE_REGFILE/S6_tb/formal/`。

| Requirement | VF | VS | FP | Evidence |
|---|---|---|---|---|
| F-001 | VF-001 | VS-001 | - | `sim/results/VS-001.log`; `S8_signoff/evidence/lint.log`; `S8_signoff/evidence/interface_check.log`* |
| F-002 | VF-002 | VS-002 | - | `sim/results/VS-002.log`; `S8_signoff/evidence/lint.log`; `S8_signoff/evidence/cdc_structure.log`* |
| F-003 | VF-003 | VS-003, VS-004 | FP-001, FP-023, FP-028 | `formal/FP-001.log`; `formal/FP-023.log`; `formal/FP-028.log`; `sim/results/VS-003.log`; `sim/results/VS-004.log` |
| F-004 | VF-004 | VS-005 | - | `sim/results/VS-005.log` |
| F-005 | VF-003 | VS-003, VS-004 | FP-001, FP-023, FP-028 | 同 F-003 |
| F-006 | VF-005 | VS-006, VS-007, VS-041 | FP-028 | `formal/FP-028.log`; `sim/results/VS-006.log`; `VS-007.log`; `VS-041.log` |
| F-007 | VF-003 | VS-003, VS-004 | FP-001, FP-023, FP-028 | 同 F-003 |
| F-008 | VF-006 | VS-008 | FP-026 | `formal/FP-026.log`; `formal/reference_functions_review.md`; `sim/results/VS-008.log` |
| F-009 | VF-002 | VS-002 | - | `sim/results/VS-002.log`; `S8_signoff/evidence/lint.log`; `S8_signoff/evidence/cdc_structure.log`* |
| F-010 | VF-007 | VS-009 | FP-002, FP-003 | `formal/FP-002.log`; `FP-003.log`; `sim/results/VS-009.log`; `sim/results/assertions.log` |
| F-011 | VF-008 | VS-010 | FP-007, FP-008 | `formal/FP-007.log`; `FP-008.log`; `sim/results/VS-010.log`; `assertions.log` |
| F-012 | VF-008 | VS-010 | FP-007, FP-008 | 同 F-011 |
| F-013 | VF-009 | VS-011 | FP-009, FP-010 | `formal/FP-009.log`; `FP-010.log`; `formal/monitor_independence_review.md`; `sim/results/VS-011.log`; `assertions.log` |
| F-014 | VF-009 | VS-011 | FP-009, FP-010 | 同 F-013 |
| F-015 | VF-010 | VS-015, VS-016, VS-045 | FP-014 | `formal/FP-014.log`; `sim/results/VS-015.log`; `VS-016.log`; `VS-045.log` |
| F-016 | VF-011 | VS-012, VS-013, VS-014 | FP-015 | `formal/FP-015.log`; `sim/results/VS-012.log`; `VS-013.log`; `VS-014.log` |
| F-017 | VF-012 | VS-012, VS-017, VS-018 | FP-004, FP-005, FP-006, FP-011, FP-012, FP-013 | `formal/FP-004/005/006/011/012/013.log`; `sim/results/VS-012/017/018.log` |
| F-018 | VF-013 | VS-019, VS-020, VS-021 | FP-016, FP-017, FP-029 | `formal/FP-016/017/029.log`; `sim/results/VS-019/020/021.log` |
| F-019 | VF-009 | VS-011 | FP-009, FP-010 | 同 F-013 |
| F-020 | VF-014 | VS-022, VS-023 | FP-025 | `formal/FP-025.log`; `sim/results/VS-022.log`; `VS-023.log` |
| F-021 | VF-015 | VS-024, VS-025 | FP-024, FP-025, FP-030 | `formal/FP-024/025/030.log`; `sim/results/VS-024/025.log` |
| F-022 | VF-015 | VS-024, VS-025 | FP-024, FP-025, FP-030 | 同 F-021 |
| F-023 | VF-016 | VS-026, VS-027 | FP-024 | `formal/FP-024.log`; `sim/results/VS-026.log`; `VS-027.log` |
| F-024 | VF-017 | VS-028 | - | `sim/results/VS-028.log` |
| F-025 | VF-018 | VS-022, VS-040 | - | `sim/results/VS-022.log`; `VS-040.log` |
| F-026 | VF-019 | VS-043 | FP-027 | `formal/FP-027.log`; `sim/results/VS-043.log` |
| F-027 | VF-016 | VS-026, VS-027 | FP-024 | 同 F-023 |
| F-028 | VF-020 | VS-044 | - | `sim/results/VS-044.log` |
| F-029 | VF-020 | VS-044 | - | 同 F-028 |
| F-030 | VF-021 | VS-029 | - | `sim/results/VS-029.log` |
| F-031 | VF-022 | VS-030, VS-042 | - | `sim/results/VS-030.log`; `VS-042.log` |
| F-032 | VF-023 | VS-031 | FP-022, FP-029 | `formal/FP-022.log`; `FP-029.log`; `sim/results/VS-031.log`; `assertions.log` |
| F-033 | VF-024 | VS-032 | FP-019 | `formal/FP-019.log`; `sim/results/VS-032.log` |
| F-034 | VF-022 | VS-030, VS-042 | - | 同 F-031 |
| F-035 | VF-024 | VS-032 | FP-019 | 同 F-033 |
| F-036 | VF-021 | VS-029 | - | 同 F-030 |
| F-037 | VF-022 | VS-030, VS-042 | - | 同 F-031 |
| F-038 | VF-024 | VS-032 | FP-019 | 同 F-033 |
| F-039 | VF-025 | VS-033 | FP-018 | `formal/FP-018.log`; `sim/results/VS-033.log` |
| F-040 | VF-030 | VS-038 | - | `sim/results/VS-038.log`; `assertions.log` |
| F-041 | VF-026 | VS-034 | FP-021 | `formal/FP-021.log`; `sim/results/VS-034.log` |
| F-042 | VF-027 | VS-035 | FP-019, FP-021 | `formal/FP-019.log`; `FP-021.log`; `sim/results/VS-035.log` |
| F-043 | VF-023 | VS-031 | FP-022, FP-029 | 同 F-032 |
| F-044 | VF-023 | VS-031 | FP-022, FP-029 | 同 F-032 |
| F-045 | VF-026 | VS-034 | FP-021 | 同 F-041 |
| F-046 | VF-009 | VS-011 | FP-009, FP-010 | 同 F-013 |
| F-047 | VF-031 | VS-039 | FP-030 | `formal/FP-030.log`; `sim/results/VS-039.log` |
| F-048 | VF-024 | VS-032 | FP-019 | 同 F-033 |
| F-049 | VF-014 | VS-022, VS-023 | FP-025 | 同 F-020 |
| F-050 | VF-002 | VS-002 | - | 同 F-009 |
| F-051 | VF-026 | VS-034 | FP-021 | 同 F-041 |
| F-052 | VF-003 | VS-003, VS-004 | FP-001, FP-023, FP-028 | 同 F-003 |
| F-053 | VF-028 | VS-036 | FP-020 | `formal/FP-020.log`; `sim/results/VS-036.log` |
| F-054 | VF-029 | VS-037 | FP-022 | `formal/FP-022.log`; `sim/results/VS-037.log` |
| F-055 | VF-012 | VS-012, VS-017, VS-018 | FP-004, FP-005, FP-006, FP-011, FP-012, FP-013 | 同 F-017 |
| F-056 | VF-012 | VS-012, VS-017, VS-018 | FP-004, FP-005, FP-006, FP-011, FP-012, FP-013 | 同 F-017 |
| F-057 | VF-010 | VS-015, VS-016, VS-045 | FP-014 | 同 F-015 |

`*` S8 补充证据：vplan 中 VF-001/VF-002 的 `S6_tb/evidence/interface_check.log` 和
`S6_tb/evidence/cdc_structure.log` 未生成；S8 在 `S8_signoff/evidence/` 重新生成了等价
检查（23/23 ports、7/7 CDC/RDC）。这是**路径引用 gap**，不是功能证据缺失；ACCEPT 条件
见 `signoff.md`。

## 4. 16 个 hard gate 结果

| HG | 项目 | 结果 | 证据 / 说明 |
|---|---|---|---|
| HG-001 | Regression failures | **PASS** | S8 smoke 40/40；full 640/640；0 fail/timeout/skip/waived |
| HG-002 | Assertion failures | **PASS** | `sim_full/assertions.log`：72 checks，0 failures |
| HG-003 | Functional coverage | **OPEN / CONDITIONAL** | 153/154；唯一缺口 VC-029；proposed waiver 未批准 |
| HG-004 | Cross coverage | **PASS** | 102/102 |
| HG-005 | Code coverage | **PASS** | line 96.43% ≥95%；toggle 100% ≥85% |
| HG-006 | Formal closure | **PASS** | 30/30 PASS；单 proof <120 s；总 25.9 s <60 min |
| HG-007 | Lint errors | **PASS** | 0 errors / 0 warnings |
| HG-008 | Synthesis structural | **PASS** | check 0 problems；199 FF / 346 LUT4 vs 201/340 |
| HG-009 | CDC/RDC and 2FF | **PASS** | VS-002 7/7；S8 `cdc_structure.log` 7/7 |
| HG-010 | Reset / abort / 2FF release | **PASS** | VS-003/004/006/007/041；FP-001/023/028 |
| HG-011 | Fixed 2-cycle / no alias | **PASS** | VS-012/017/018；FP-004/005/006/011/012/013 |
| HG-012 | RAW at AR edge | **PASS** | VS-019/020/021；FP-016/017/029 |
| HG-013 | Error responses / no side effects | **PASS** | VS-024/025/026/027/039/043；FP-024/025/027/030 |
| HG-014 | PROT ignored / ENABLE non-gating | **PASS** | VS-008/038；FP-026；reference review |
| HG-015 | Traceability / waivers | **CONDITIONAL** | 57/57 F、31/31 VF、45 VS、30 FP；2 个辅助路径缺失；VC-029 待批 |
| HG-016 | Delivery / hashes / gate order | **CONDITIONAL** | gate order/hash/delivery 全 PASS；VC-029 仍未解决 |

结论：**13 个 PASS，3 个 CONDITIONAL/OPEN，0 个未解释的 red check**。HG-003/HG-015/HG-016
的关闭条件是人在 ACCEPT 时批准 VC-029 waiver，并确认 VF-001/VF-002 的 S8 等价结构
证据可替代缺失的 S6 辅助 log。

## 5. Regression 详情

| Tier | Tests | Passed | Failed | Timeout | Skipped | Waived | 证据 |
|---|---:|---:|---:|---:|---:|---:|---|
| Smoke | 40 | 40 | 0 | 0 | 0 | 0 | `evidence/sim_smoke/smoke.log` |
| Full | 640 | 640 | 0 | 0 | 0 | 0 | `evidence/sim_full/regression_counts.yaml` |
| Full directed | 40 | 40 | 0 | 0 | 0 | 0 | `evidence/sim_full/full_directed.log` |
| Full seeds | 120 seeds × 5 | 120/120 seeds | 0 | 0 | 0 | 0 | `evidence/sim_full/full_seeds.log` |

- `evidence/sim_full/full_summary.log`：40 条 directed PASS + 120 条 seed PASS。
- `evidence/sim_full_stdout.log`：`TOTAL: 640 tests, 640 passed, 0 failed, 0 timeouts,
  0 skipped; VERDICT: PASS; FULL: PASS`。
- 45/45 `VS-xxx.log` 存在。
- 任何超时都按失败计；本次 0 超时。

## 6. 静态检查详情

| 检查 | 结果 | 证据 |
|---|---|---|
| Lint errors | 0 | `evidence/lint.log` |
| Lint warnings | 0 | 同上 |
| Latch | 无 | `evidence/synth.log`（check 0 problems） |
| Multi-driver | 无 | 同上 |
| Undriven | 无 | 同上 |
| Combinational loop | 无 | 同上 |
| FF count | 199 | `evidence/synth.log`、`synth_lut4.log` |
| LUT4 count | 346 | `evidence/synth_lut4.log` |
| Single clock | aclk | `evidence/cdc_structure.log` |
| 2FF CDC paths | 2（irq + reset），4 个 ASYNC_REG flop | 同上 |
| irq_src_i fanout | 只到 `u_irq_sync.d_i` | 同上 |
| aresetn fanout | 只到 `u_reset_sync.arst_ni` | 同上 |
| rst_n driver | 只来自 `u_reset_sync` | 同上 |
| Top-level always | 无 | 同上 |
| Icarus elaboration (optional) | **ABANDONED / timed out**（>2 h，被 orchestrator 终止；无输出） | `evidence/icarus.log`（空）；Icarus 不是 must-pass，Verilator 是权威签核仿真器 |

综合预算：201 FF / 340 LUT4，±20% 为 160.8..241.2 FF / 272..408 LUT4。实测 199 FF
（-1.0%）和 346 LUT4（+1.8%），均在预算内。

## 7. Coverage 详情

### 7.1 Functional（35 coverpoints / 154 bins）

- 命中：**153/154**；唯一未命中 bin：`VC-029 sync_latency_2_samples`。
- 35 个 coverpoint 中 34 个满命中；VC-029 为 2/3。
- 未命中原因见第 8 节 waiver；不是测试 seed 不够，而是批准结构下不可达。
- 证据：`evidence/sim_full/coverage_functional.txt`；合并输入 121 runs。

### 7.2 Cross（12 coverpoints / 102 bins）

- 命中：**102/102**；无 cross hole。
- 证据：`evidence/sim_full/coverage_cross.txt`。

### 7.3 Code coverage

| 指标 | 结果 | 目标 | 判定 |
|---|---:|---:|---|
| Line | 96.43%（54/56） | ≥95% | PASS |
| Toggle | 100.00%（1702/1702） | ≥85% | PASS |
| Branch | 只报告 | 无比数字门禁 | 已报告 |

未覆盖的两行是 `reg_block.sv` 的 `unique case` 穷举 `default` 分支（read mux 与
write case），属于安全兜底，不是功能空洞。S8 用独立的 `coverage` 目标复跑了 121 个
run，结果与 S6 完全一致（line 54/56、toggle 1702/1702）；annotated source 在
`evidence/sim_cov/coverage/annotated/reg_block.sv`。S6 的对应文件也通过 S7 记录的
哈希核对，未被事故改变。

## 8. Formal 详情

| FP | Mode | Depth | Result | Time (s) | Log |
|---|---|---:|---|---:|---|
| FP-001 | prove | 12 | PASS | 1.07 | `evidence/formal/FP-001.log` |
| FP-002 | prove | 6 | PASS | 0.77 | `FP-002.log` |
| FP-003 | prove | 6 | PASS | 0.72 | `FP-003.log` |
| FP-004 | prove | 12 | PASS | 0.92 | `FP-004.log` |
| FP-005 | prove | 12 | PASS | 0.87 | `FP-005.log` |
| FP-006 | prove | 12 | PASS | 0.82 | `FP-006.log` |
| FP-007 | prove | 12 | PASS | 0.92 | `FP-007.log` |
| FP-008 | prove | 12 | PASS | 0.92 | `FP-008.log` |
| FP-009 | prove | 16 | PASS | 1.17 | `FP-009.log` |
| FP-010 | prove | 8 | PASS | 0.83 | `FP-010.log` |
| FP-011 | prove | 8 | PASS | 0.77 | `FP-011.log` |
| FP-012 | prove | 8 | PASS | 0.72 | `FP-012.log` |
| FP-013 | prove | 6 | PASS | 0.72 | `FP-013.log` |
| FP-014 | prove | 12 | PASS | 0.92 | `FP-014.log` |
| FP-015 | prove | 10 | PASS | 0.87 | `FP-015.log` |
| FP-016 | bmc | 12 | PASS | 0.87 | `FP-016.log` |
| FP-017 | bmc | 12 | PASS | 0.92 | `FP-017.log` |
| FP-018 | prove | 12 | PASS | 0.98 | `FP-018.log` |
| FP-019 | prove | 12 | PASS | 0.94 | `FP-019.log` |
| FP-020 | prove | 16 | PASS | 1.17 | `FP-020.log` |
| FP-021 | prove | 12 | PASS | 0.82 | `FP-021.log` |
| FP-022 | prove | 8 | PASS | 0.82 | `FP-022.log` |
| FP-023 | prove | 8 | PASS | 0.77 | `FP-023.log` |
| FP-024 | prove | 8 | PASS | 0.78 | `FP-024.log` |
| FP-025 | prove | 8 | PASS | 0.72 | `FP-025.log` |
| FP-026 | prove | 8 | PASS | 0.82 | `FP-026.log` |
| FP-027 | prove | 6 | PASS | 0.72 | `FP-027.log` |
| FP-028 | prove | 12 | PASS | 0.98 | `FP-028.log` |
| FP-029 | bmc | 12 | PASS | 0.87 | `FP-029.log` |
| FP-030 | prove | 8 | PASS | 0.72 | `FP-030.log` |

`FP-016/017/029` 是 `bmc depth 12` 的有界证明；其无界性不在本次 signoff 声明内。
`FP-026` 的 reference functions 独立性和 `FP-009` 的 monitor 独立性由
`reference_functions_review.md`、`monitor_independence_review.md` 记录，S8 已读取。

## 9. Waiver 表

| ID | Coverpoint/bin | Owner | Status | Rationale | Review point |
|---|---|---|---|---|---|
| W-001 / S6-OQ1 | `VC-029 sync_latency_2_samples` | `tb-engineer` | **proposed — not approved** | 已批准 2FF + 第二级边沿检测结构下，raw high → status set 最少 3 个 aclk 边沿（ff1、ff2、ff2_q）；2-sample bin 需要 `ff1` 或 raw 边沿检测，F-051 明确禁止。`sync_latency_3_samples` 已由 VS-034/035/036 命中。 | `ACCEPT`（human） |

该 waiver **没有**在 S8 被标记为 approved/waived/resolved。S8 manifest 的
`open_questions` 保持 0，避免把 waiver 误当作 S8 阶段的实现问题；它作为 ACCEPT 的
显式条件记录在本文件、`signoff.md` 和交付 README。人批准后，应把批准人/时间/理由
补写到本表，并在 `gates.yaml` 的 ACCEPT note 中引用。

## 10. Traceability gaps 与残余风险

### 10.1 Gaps

| ID | Gap | 影响 | 处置 |
|---|---|---|---|
| G-001 | `VF-001` 引用的 `S6_tb/evidence/interface_check.log` 不存在 | 该辅助 log 未生成；但 VS-001 已执行 23/23 port 检查并 PASS，S8 `interface_check.log` 独立复现 23/23 | 非功能缺口；请人在 ACCEPT 确认 S8 等价证据 |
| G-002 | `VF-002` 引用的 `S6_tb/evidence/cdc_structure.log` 不存在 | VS-002 已执行 7/7 CDC/RDC 检查并 PASS，S8 `cdc_structure.log` 独立复现 7/7 | 同上 |

### 10.2 Residual risks

| ID | 风险 | Owner | 说明 |
|---|---|---|---|
| R-001 | 无 STA / 时序收敛结论 | `signoff-auditor` | 只有 S3 预综合估算和 100 MHz illustrative sanity；没有时钟频率目标，不声称 timing closure |
| R-002 | 无硅后/DFT/低功耗验证 | `signoff-auditor` | 超出 block 范围；未做 scan insertion、at-speed test、power intent |
| R-003 | 不支持 burst / ID / QoS / Region / 多 outstanding | `rtl-designer` | AXI4-Lite only；主机不得发 burst，不得依赖 ID |
| R-004 | `FP-016/FP-017/FP-029` 为有界 bmc depth 12 | `tb-engineer` | 有界证明 + 定向仿真；未声明无界性 |
| R-005 | `F-053`/`VC-029` 的 2FF 延迟语义 | `tb-engineer` | 3 边沿最小延迟由结构和模型定义；物理 MTBF/亚稳态不在 block 范围 |
| R-006 | S1 model 是事务级，不是周期精确 | `tb-engineer` | 寄存器/IRQ 状态精确；T/T+1/T+2、反压、同沿仲裁由 TB checker 与 formal 负责 |
| R-007 | `S6_RESULTS_DIR` 复跑路径风险 | `signoff-auditor` | S6 Makefile 默认写 S6 结果目录；复跑必须显式传 `RESULTS_DIR` 和 `S6_RESULTS_DIR`。S7 曾因此覆盖 3 个文件并恢复；S8 已全部重定向并复核哈希 |
| R-008 | `VC-029` waiver 未批准 | `tb-engineer` | functional coverage 保持 153/154；ACCEPT 前必须人批准 |
| R-009 | S5/S6/S7 为 `ready_for_review`，尚无独立 gate | `rtl-orchestrator` | ACCEPT 是覆盖 S5-S8 的人工 gate；本 signoff 不替代它 |
| R-010 | 可选 Icarus smoke 超时并终止 | `signoff-auditor` | 运行超过 2 小时未完成，被 orchestrator 终止；`icarus.log` 为空，未产生输出；Icarus 不是 must-pass，不作为证据，未重启 |

## 11. 复现命令

```bash
cd /data/opencode/rtl-agent
source scripts/env.sh

# deterministic static checks
python3 -m rtlctl lint AXI_LITE_REGFILE --top axi_lite_regfile
python3 -m rtlctl synth AXI_LITE_REGFILE --top axi_lite_regfile
make -C flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence lut4
make -C flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence structure

# regression into S8-owned paths
scripts/tb_make.sh AXI_LITE_REGFILE smoke \
  RESULTS_DIR=$PWD/flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/sim_smoke \
  S6_RESULTS_DIR=$PWD/flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/sim_smoke \
  ARTIFACTS_DIR=$PWD/flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/artifacts \
  SIM_BUILD=$PWD/flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/sim_build_smoke
scripts/tb_make.sh AXI_LITE_REGFILE full \
  RESULTS_DIR=$PWD/flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/sim_full \
  S6_RESULTS_DIR=$PWD/flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/sim_full \
  ARTIFACTS_DIR=$PWD/flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/artifacts \
  SIM_BUILD=$PWD/flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence/sim_build_full

# formal into S8-owned copy
make -C flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence prepare-formal formal-rerun formal-audit

# independent code coverage rerun into S8-owned copy
make -C flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence prepare-coverage coverage-rerun

# audits / model / delivery
make -C flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence \
  hash-audit traceability coverage-audit regression-audit model-selftest delivery

# delivery hash check
cd deliver/AXI_LITE_REGFILE && sha256sum -c SHA256SUMS
```

`S8_signoff/evidence/hash_audit.log` 中的 164 行是当前文件的哈希基线；任何 S1-S7
manifest 或 gate review 变化都会使该审计失败，并应重新生成 S8 报告和 ACCEPT review。
