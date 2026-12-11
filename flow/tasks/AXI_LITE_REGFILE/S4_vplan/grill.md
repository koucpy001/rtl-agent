# S4 设计拷问记录：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S4_vplan` |
| Gate | `G3` |
| Owner | `verif-planner` |
| Status | 28/28 resolved；0 open；0 waived |
| Method | `rtl-design-grilling` S4 checklist + 自审 |
| Inputs | `../S1_spec/spec.md`、`../S1_spec/regmap.yaml`、`../S1_spec/model.py`、`../S3_microarch/*`、`../reviews/G2-review.md` |

本记录在 `ready_for_review` 前完成。每个问题都改变了 must-pass 范围、证据路径、
覆盖 bin、formal 假设或回归预算；没有为了“看起来完整”而保留的问题。

## 1. 拷问表

| ID | Question | Answer / evidence | Decision | Status | Owner |
|---|---|---|---|---|---|
| GQ-S4-01 | 哪个 must-pass feature 的证据路径最弱？如果它失败，现有计划能否定位到具体阶段？ | 最弱的是 `VF-012` 的 2-cycle 证据：功能值正确但 pulse 被保持/alias 时，普通 scoreboard 看不出来。计划用 `FP-004`..`FP-013` 分别证明 T+1 无响应、T+2 响应、pulse 1 拍、无 alias，并用 `VS-012/VS-017/VS-018` 给出波形级证据。 | `VF-012` 的 evidence 必须逐项包含 `VS-012`、`VS-017`、`VS-018` 与 `FP-004`、`FP-005`、`FP-006`、`FP-011`、`FP-012`、`FP-013` 的 per-item 路径；当前 vplan 的 VF-012 evidence 列表已全部包含这 9 条。 | resolved | verif-planner |
| GQ-S4-02 | 哪个 requirement 只被“没有 crash”检查？ | 没有。`F-001` 用端口/位宽比较；`F-002/F-009/F-050` 用结构扫描；`F-026` 用编码断言；`F-057` 用吞吐计数和 T+3 断言。每个 F 都有可失败的判据。 | 保留 31 个 VF 全部 must-pass；不接受“编译通过即通过”。 | resolved | verif-planner |
| GQ-S4-03 | 哪些 coverage bin 可以在不触发真实交互的情况下被命中？ | `VC-005`（PROT 值）和 `VC-023`（wstrb）如果只发单笔写，会在没有并发/反压时命中；`CX-001`/`CX-003` 需要顺序或反压与另一条件同时发生。计划要求覆盖采样在 full regression 的固定 seed 集合上，`CX-001` 的每个 bin 必须由同一次事务同时满足顺序和 BREADY 条件。 | 交叉覆盖的 bin 定义写成“同时条件”，不用两个独立 coverpoint 的笛卡尔积代替；`CX-001`..`CX-012` 的 hypothesis 明确要捕获的交互。 | resolved | verif-planner |
| GQ-S4-04 | 哪个 formal 假设可能把 bug 假设掉？ | 最大的风险是主机合规假设被写成“AW/W 总是同沿”或“BREADY 总是 1”。计划只保留 AXI 合规（VALID/载荷稳定、复位期间不驱动 VALID）和 reset 序列；`bready`/`rready`/`irq_src_i` 全部自由，AW/W 顺序不约束。`FP-004`..`FP-006` 不用“响应可以晚到”弱化。 | 全局假设限定为 A1 + reset 序列 + 二进制输入；任何属性额外假设必须写在该 FP 的 `assumptions` 并说明不隐藏结论。 | resolved | verif-planner |
| GQ-S4-05 | 缺少 reset、error、backpressure、boundary、concurrency 中的哪一类？ | 五类都有：reset `VS-003/004/005/006/007/036/041`；error `VS-024/025/026/027/039/043`；backpressure `VS-010/045`；boundary `VS-023/024/025`；concurrency `VS-015`。同沿 AW+W、AW-first、W-first 分别有 `VS-012/013/014`。 | 保持 45 个场景；任何新增 F 或协议边界必须先加场景再改 must-pass。 | resolved | verif-planner |
| GQ-S4-06 | 如果 G3 要求放宽一个 must-pass，计划怎么处理？ | must-pass 范围是 G3 契约；agent 不能自行降级。若 G3 要求放宽，必须写新的 G3 disposition，记录被放宽的 VF、理由、impact、review point，并同步 coverage/formal/signoff 计数。 | 不预批任何 waiver；`coverage.yaml#waivers` 和 `signoff.yaml#coverage_closure.waivers` 都为空。 | resolved | verif-planner |
| GQ-S4-07 | seed 预算真的覆盖随机空间，还是反复走同一条路径？ | 120 个 seed 覆盖 AW/W 顺序、随机间隔（0..17 拍）、BREADY/RREADY 随机反压、随机地址（mapped/RO/error）和随机 irq_src_i 电平。`VS-011` 统计响应计数，`VS-015` 统计 B/R 顺序，`VS-040` 用 model.py 比对状态。 | smoke 10 seeds 只做快速回归；full 120 seeds 必跑全部 random 场景；失败保留 seed 并原样复跑。 | resolved | verif-planner |
| GQ-S4-08 | 2-cycle 契约的 off-by-one 风险在哪里？ | 风险在三处：`bvalid_d1_q`/`rvalid_s1_q` 被保持；output stage 在 T+1 而不是 T+1 沿装载；busy 只覆盖到 T+1，导致 T+2 接受下一请求。`FP-004`（T+1 无 B/R）、`FP-005/006`（T+2 响应）、`FP-011/012`（pulse 1 拍）、`FP-014`（T+1/T+2 READY=0）分别覆盖。 | 任何一项失败都按 RTL bug 处理，不改 2-cycle 契约；若契约本身要改，回 G1。 | resolved | verif-planner |
| GQ-S4-09 | read-after-write 的 T 可见和 T+1 pre-edge 是否只测了 SCRATCH？ | 不是。`VC-014/VC-015` 和 `CX-012` 覆盖 SCRATCH、SCRATCH2、CTRL→STATUS[0]、IRQ_STATUS W1C、IRQ_ENABLE→STATUS[1]、irq_o→STATUS[1]、W1C clear。`VS-021` 显式做 8 个 T/T+1 组合。 | `VF-013` 必须同时有 `FP-016`、`FP-017`、`FP-029` 和 `VS-019/020/021`；缺 W1C/IRQ/STATUS 不算闭合。 | resolved | verif-planner |
| GQ-S4-10 | 4 核 / 3 GB 预算下，full tier 真的能跑完吗？ | 仿真 4 workers 峰值约 2.4 GB；formal 单进程约 1.5 GB；并行会超过 3 GB。计划把 full 分成串行阶段：仿真 <= 25 分钟、formal <= 60 分钟、lint/synth <= 10 分钟，总计 <= 1 小时 35 分钟。30 个 proof 按单 proof 120 s 计算 worst-case = 60 分钟，正好等于 formal tier 预算。 | full tier 串行；单 proof 120 s 超时后按 `formal.yaml#downgrade_policy` 降级并记录 residual risk；不得静默删属性或把 aggregate 当 per-proof 通过。 | resolved | verif-planner |
| GQ-S4-11 | S1 model.py 的周期精度限制会不会让 scoreboard 给出假 PASS？ | 会，如果不把周期检查放在 TB/formal。model.py 只保证事务边界；`T/T+1/T+2`、反压、同沿 set-wins、RAW 仲裁由 TB checker 和 FP 负责。`vplan.yaml#oracle.tb_cycle_checks` 明确列出。 | scoreboard 只比较事务级 (data, resp, state)；周期级必须由 SVA/formal 单独证明；model self-test 失败时 scoreboard 证据无效。 | resolved | verif-planner |
| GQ-S4-12 | branch coverage 为什么只报告？会不会掩盖未测试分支？ | branch 在 8 寄存器小设计里受 `unique case` 编码和常量折叠影响，数字不稳定；line >= 95%、toggle >= 85% 是硬门禁，branch 低于 90% 要在 S8 解释。功能覆盖从 spec 派生，不依赖 branch 数字。 | branch 只报告；line/toggle 硬门禁；任何 branch 缺口必须在 `evidence.md` 写出未覆盖条件和影响。 | resolved | verif-planner |
| GQ-S4-13 | PROT 和 CTRL.ENABLE 是否可能被“顺带”测过，而没有专门证据？ | 不能。`VS-008` 穷举 8 个 PROT 值 × 读写 × mapped/RO/error；`VS-038` 在 ENABLE=0/1 下跑同一访问矩阵；`FP-026`/`FP-022` 分别证明 PROT 不参与、ENABLE 不门控。`HG-014` 把两组证据列为硬门禁。 | PROT/ENABLE 各自有独立 HG，不能合并进“其他功能覆盖”。 | resolved | verif-planner |
| GQ-S4-14 | 事务中途复位只测一个阶段够吗？ | 不够。`VS-006` 覆盖 AW-only、W-only、T、T+1、T+2；`VS-007` 覆盖 AR T、T+1、T+2；`VS-041` 覆盖 5 个写/读状态和并发 1W+1R。`FP-028` 证明任意复位拍清 pending/busy/流水线。 | reset 证据必须覆盖至少 T、T+1、T+2 和 B/R pending；只测 idle 复位不算闭合。 | resolved | verif-planner |
| GQ-S4-15 | G2 OBS-01/OBS-02 的非法状态要不要进 must-pass？ | 不进合法功能路径。OBS-01（pulse+output 同拍）和 OBS-02（both-pending）从复位和合规主机不可达；`fsm.md` §7.2 说它们是故障注入/SEU 路径。把非法状态当功能路径会要求 RTL 增加检测逻辑，改变合法行为。 | 不把非法状态加入 must-pass；在 `signoff.yaml#residual_risks` 记录 R-004；S6 可加非法状态断言但不作为 G3 门槛。 | resolved | verif-planner |
| GQ-S4-16 | `rd_ready`/`rd_valid` 是有意 unused，覆盖/断言会不会误把它们当功能信号？ | 不会。`rd_ready` 恒为 `rst_ni`，`rd_valid` 只做 lint sink；读数据由 `rd_addr=araddr_q` 和当前状态组合产生。`FP-013` 只检查 `rd_valid == rvalid_s1_q`，不把 `rd_valid` 当读使能。 | lint waiver 只允许文档化的 unused sink；formal/TB 不得用 `rd_ready` gate `rvalid_s1_q`。 | resolved | verif-planner |
| GQ-S4-17 | `irq_o` 公式里有 `rst_ni`，是否与 F-043 的纯 OR 公式冲突？ | 不冲突。F-005/F-052 要求内部复位期间 `irq_o=0`；`rst_ni && \|(status & enable)` 在复位释放后与 F-043 等价。G2 review OBS-06 已确认这是 reset gating。 | 保留 reset gating；`FP-022` 在 `rst_n=1` 时证明纯 OR，复位拍证明 0。 | resolved | verif-planner |
| GQ-S4-18 | 地址解码只比较 `addr[11:5]`，会不会把 4 KB 之外的别名漏掉？ | `ADDR_W=12`，端口只有 12 位，4 KB 之外的地址不存在；`addr[11:5]!=0` 全部未映射。`VS-023` 扫描 0x020/0x0FC/0x7FC/0xFFC/0xFFF 和 addr[11:5] 边界，`FP-025` 证明 one-hot 和未映射。 | 解码宽度固定 12；若未来参数化到更大地址，必须回 G1 并重做别名扫描。 | resolved | verif-planner |
| GQ-S4-19 | W1C set-wins 的 formal 属性会不会被 clear 路径的假设削弱？ | `FP-018` 直接断言 `irq_rising[i] && irq_clear[i] \|=> irq_status_q[i]`，没有假设 clear 或 set 的优先级；`FP-019` 另外证明 W1C 不能置位。反向实现（先 OR 再 AND ~clear）会立即产生反例。 | set-wins 必须由 `FP-018` + `VS-033` 双证据；不允许用“set 和 clear 不会同沿”假设。 | resolved | verif-planner |
| GQ-S4-20 | per-bit arming 的第三个沿规则是否可能只被“最终 armed”覆盖？ | 不能。`FP-020` 分三条：`arm_count<2` 时 armed 不变；`arm_count==2` 时 `armed \|= ~ff2`；未 armed 的 bit 即使 ff2 高也不置 status。`VS-036` 在复位释放后逐沿检查 `arm_count` 和 bit3 高穿复位。 | 只测“最终会 armed”不算闭合；必须证明第三个沿前不 armed、current ff2 低才 armed、高穿复位只阻止该 bit。 | resolved | verif-planner |
| GQ-S4-21 | 所有 evidence 路径现在都不存在，G3 怎么判断不是空头承诺？ | S4 的 evidence 是 planned path，不是已完成证据；G3 审的是计划是否可执行、路径是否具体到场景/FP、owner 是否明确。S6/S8 必须按路径生成文件；`signoff.yaml#hard_gates` 和 manifest 的 evidence 索引会在 ACCEPT 前逐项核对存在性和内容。 | G3 接受 planned path；ACCEPT 只接受真实存在的证据。S4 manifest 的 evidence 只列已存在的 `grill.md` 和 `evidence/plan_check.log`。 | resolved | verif-planner |
| GQ-S4-22 | 全零 wstrb 写 RO 和 RW 的行为是否都有场景？ | 有。`VS-026` 对 RO 写 0x0 期望 SLVERR；`VS-028` 对 RW/W1C 写 0x0 期望 OKAY 且无变化；`CX-004` 把 zero/full strobe 与 misaligned/unmapped/RO 交叉。 | 零 strobe 是 must-pass 边界，不允许只测 full strobe。 | resolved | verif-planner |
| GQ-S4-23 | 错误读的 `rdata=0` 是否在 DECERR 和 SLVERR 两条路径都检查？ | 读只有 DECERR（映射读不会 SLVERR）；`VS-024/VS-025` 检查非对齐/未映射读 `rdata=0`，`VS-039` 做错误前后快照。写 SLVERR 没有 rdata；`VS-026` 检查无副作用。 | 读错误 `rdata=0` 是 must-pass；写错误只检查响应和无副作用。 | resolved | verif-planner |
| GQ-S4-24 | X/亚稳态和异步输入相位是否被过度假设？ | formal 假设输入是二进制 0/1，不建模 X/亚稳态；这是形式建模边界。`irq_src_i` 的相位和电平持续时间完全自由，`VS-034` 用随机异步相位和至少 1 个 aclk 周期的电平测试；亚周期脉冲不在 level-sensitive 保证范围。物理 MTBF 不在 block 范围。 | 不把“irq_src_i 不在时钟沿变化”写成假设；X/MTBF 作为 residual risk R-005。 | resolved | verif-planner |
| GQ-S4-25 | 读写并发的 B/R 顺序是否被假设成固定顺序？ | 没有。`VS-015` 允许 B 先于 R、R 先于 B，`CX-002` 两个顺序 bin 都必须命中；`FP-009` 只计数，不约束顺序。 | B/R 无顺序保证是 must-pass；任何要求固定顺序的 checker 都是 bug。 | resolved | verif-planner |
| GQ-S4-26 | 如果 S5 RTL 的层次名与 formal harness 不同，属性会不会失效？ | `formal.yaml#harness.harness_signals` 允许 S5/S6 调整层次名，但要求保留等价观测点（pending/busy/pulse/output/ff2/armed）。属性本身引用语义信号，不绑定文件名。 | S6 必须在 `formal.yaml` 更新实际层次路径并重跑全部 FP；不得因为改名删属性。 | resolved | verif-planner |
| GQ-S4-27 | 45 个场景 + 120 seeds 是否会让 smoke 超过 2 分钟？ | smoke 只跑 `VS-001..VS-010` 定向核心 + 10 seeds，不跑 formal/lint/synth；单场景 < 2 秒，10 seeds < 30 秒，预计 60-90 秒。若超过 2 分钟，先把最长定向场景移到 full，绝不减 seed。 | smoke 预算 < 2 分钟；超时处理顺序：移场景到 full -> 优化 TB -> 最后才由人决定缩范围。 | resolved | verif-planner |
| GQ-S4-28 | 这份计划有没有发明 spec 之外的需求？ | 没有。每个 VF 追溯到 F-001..F-057；`F-001..F-057` 全覆盖，没有新增功能、寄存器、错误码或时序数字。G2 OBS-01/02 只作为 residual risk，不作为新需求。 | 计划只引用冻结 G1/G2；任何新需求必须回 G1/G2。 | resolved | verif-planner |

## 2. Unresolved items

无。`vplan.yaml`、`coverage.yaml`、`formal.yaml`、`signoff.yaml` 的 open question、
waiver 和 blocker 都为空；28/28 问题 resolved。

## 3. Decisions changed by this grill

1. `VF-012` 的 evidence 从“定时场景”加强为“定时场景 + FP-005/006/011/012/013”，
   防止功能值正确但 pulse/alias 错误。
2. `VF-013` 的 RAW 证据从 SCRATCH 扩展到 W1C/IRQ/STATUS，并要求 `FP-029`。
3. full tier 明确串行 formal 和仿真，避免 4-core/3 GB 下并行超过 3 GB。
4. 不把 G2 OBS-01/OBS-02 的非法状态纳入 must-pass，改为 residual risk R-004。
5. `coverage.yaml` 的 cross bin 改为“同时条件”，避免用独立 coverpoint 的笛卡尔积
   假装命中真实交互。

## 4. Gate impact

G3 reviewer 需要确认：

- 57/57 F 映射和 31/31 VF must-pass；
- 45 个场景覆盖 reset/error/backpressure/boundary/concurrency/同沿 AW+W/AW-first/
  W-first/T-T+1-T+2/PROT/ENABLE×IRQ；
- 154 functional bins、102 cross bins 和 30 个 formal property 的计数与
  `signoff.yaml#counts` 一致；
- `coverage.yaml#waivers` 为空，没有预批 waiver；
- 4-core/3 GB 下 full tier 串行预算和 formal 超时降级政策可接受；
- 2-cycle/read-after-write 的证据不是“只测功能值”，而是包含 pulse/no-alias/
  T+1/T+2 和 W1C/IRQ/STATUS 的周期级检查。
