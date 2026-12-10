# FSM 设计：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S3_microarch` |
| Gate | `G2` |
| Owner | `microarchitect` |
| Status | Ready for G2 review |
| Basis | `microarch.md`、`../S1_spec/spec.md`、`../S2_arch/architecture.md` §8.6 |
| Companion artifacts | `microarch.md`、`timing.md`、`coding_plan.md`、`grill.md` |

本文档展开 `microarch.md` 的写通道/读通道控制。RTL 不使用枚举状态寄存器，而使用
标志位（flags）作为状态；本文档同时给出等价的 FSM 状态标签，便于评审、断言和
波形对照。

---

## 1. 设计选择：flags 而不是枚举 FSM

### 1.1 为什么用 flags

写通道的自然状态是三个标志：

- `aw_pending_q`：AW 已握手、尚未被写事务消费；
- `w_pending_q`：W 已握手、尚未被写事务消费；
- `bvalid_q`：B 响应有效、等待 `bready`。

读通道只有一个标志 `rvalid_q`。这些标志直接对应 AXI 通道的“已捕获/已响应”状态，
不需要额外的 `state_q` 枚举：

- 状态空间只有 8 种写组合和 2 种读组合，flags 比枚举更小、更直接。
- `awready`/`wready`/`arready` 是 flags 的简单组合函数，天然满足“不依赖 VALID”。
- 同周期请求 `wr_valid`/`rd_valid` 是 flags 与输入握手的组合函数；如果引入枚举
  状态，仍需要等价的组合译码，收益为零。
- 形式验证可以直接对 flags 的不变量（互斥、捕获/消费）写断言，不需要证明
  “枚举编码合法”。

### 1.2 等价状态标签

| 标签 | `aw_pending_q` | `w_pending_q` | `bvalid_q` | 说明 |
|---|---:|---:|---:|---|
| `W_IDLE` | 0 | 0 | 0 | 空闲，AW/W 都可接受。 |
| `W_AW_PENDING` | 1 | 0 | 0 | AW 已捕获，等待 W。 |
| `W_W_PENDING` | 0 | 1 | 0 | W 已捕获，等待 AW。 |
| `W_B_PENDING` | 0 | 0 | 1 | B 有效，等待 `bready`。 |
| `W_BOTH_PENDING` | 1 | 1 | 0 | **不可达**；若出现，下一拍 fire 一笔写并清两个 pending。 |
| `W_B_AW_PENDING` | 1 | 0 | 1 | **不可达**；B 与 pending 共存。 |
| `W_B_W_PENDING` | 0 | 1 | 1 | **不可达**；B 与 pending 共存。 |
| `W_B_BOTH_PENDING` | 1 | 1 | 1 | **不可达**；B 与两个 pending 共存。 |

读通道：

| 标签 | `rvalid_q` | 说明 |
|---|---:|---|
| `R_IDLE` | 0 | 空闲，AR 可接受。 |
| `R_PENDING` | 1 | R 有效，等待 `rready`。 |

标签只用于文档和断言；RTL 直接实现 flags，不增加 `state_q`。

---

## 2. 写通道状态表

| 状态 | `aw_pending_q` | `w_pending_q` | `bvalid_q` | `awready` | `wready` | 含义 |
|---|---:|---:|---:|---:|---:|---|
| `W_IDLE` | 0 | 0 | 0 | 1 | 1 | 空闲；AW/W 可同拍或任意顺序到达。 |
| `W_AW_PENDING` | 1 | 0 | 0 | 0 | 1 | 已捕获 AW；等待 W。 |
| `W_W_PENDING` | 0 | 1 | 0 | 1 | 0 | 已捕获 W；等待 AW。 |
| `W_B_PENDING` | 0 | 0 | 1 | 0 | 0 | B 有效；不接受新 AW/W，直到 `bready`。 |

`awready`/`wready` 的复位值：内部复位期间 `rst_ni=0`，两者为 0；释放后 `W_IDLE`
为 1。上表的 1/0 是 `rst_ni=1` 时的值。

### 2.1 写通道组合输出

```text
awready = rst_ni & ~aw_pending_q & ~bvalid_q
wready  = rst_ni & ~w_pending_q  & ~bvalid_q
aw_hs   = awvalid & awready
w_hs    = wvalid  & wready

aw_present = aw_pending_q | aw_hs
w_present  = w_pending_q  | w_hs
wr_valid   = rst_ni & aw_present & w_present & ~bvalid_q & wr_ready
wr_addr    = aw_pending_q ? awaddr_q : awaddr
wr_data    = w_pending_q  ? wdata_q  : wdata
wr_strb    = w_pending_q  ? wstrb_q  : wstrb
```

`wr_valid` 是 Mealy 输出（依赖输入）；`awready`/`wready` 是 state-only 组合输出
（组合 Moore，不依赖 VALID）。`bvalid`/`bresp` 是寄存器输出（Moore）。

---

## 3. 写通道转移表

下表覆盖所有合法状态和所有输入组合。`X` 表示不关心；`hold` 表示保持当前状态。

| 当前状态 | 条件 | 下一状态 | 动作/输出 |
|---|---|---|---|
| `W_IDLE` | `~aw_hs & ~w_hs` | `W_IDLE` | 无；`awready=wready=1`。 |
| `W_IDLE` | `aw_hs & ~w_hs` | `W_AW_PENDING` | `awaddr_q <= awaddr`；`aw_pending_q <= 1`；`wr_valid=0`。 |
| `W_IDLE` | `~aw_hs & w_hs` | `W_W_PENDING` | `wdata_q <= wdata`、`wstrb_q <= wstrb`；`w_pending_q <= 1`；`wr_valid=0`。 |
| `W_IDLE` | `aw_hs & w_hs` | `W_B_PENDING` | `wr_valid=1`；`wr_addr=awaddr`、`wr_data=wdata`、`wr_strb=wstrb`；`bresp_q <= wr_resp`；`bvalid_q <= 1`；两个 pending 保持 0。 |
| `W_AW_PENDING` | `~w_hs` | `W_AW_PENDING` | hold；`awready=0`、`wready=1`；`wr_valid=0`。 |
| `W_AW_PENDING` | `w_hs` | `W_B_PENDING` | `wr_valid=1`；`wr_addr=awaddr_q`、`wr_data=wdata`、`wr_strb=wstrb`；`aw_pending_q <= 0`；`bresp_q <= wr_resp`；`bvalid_q <= 1`。 |
| `W_W_PENDING` | `~aw_hs` | `W_W_PENDING` | hold；`awready=1`、`wready=0`；`wr_valid=0`。 |
| `W_W_PENDING` | `aw_hs` | `W_B_PENDING` | `wr_valid=1`；`wr_addr=awaddr`、`wr_data=wdata_q`、`wr_strb=wstrb_q`；`w_pending_q <= 0`；`bresp_q <= wr_resp`；`bvalid_q <= 1`。 |
| `W_B_PENDING` | `~bready` | `W_B_PENDING` | hold；`bvalid=1`、`bresp` 稳定；`awready=wready=0`；`wr_valid=0`。 |
| `W_B_PENDING` | `bready` | `W_IDLE` | B 握手；`bvalid_q <= 0`；下一拍 `awready=wready=1`。 |
| 任意非法 | `rst_ni=0` | `W_IDLE` | 异步复位所有 flags/载荷为 0。 |
| 任意非法 | `rst_ni=1` | 见 §7 | 自然 drain 或保持；不增加功能逻辑。 |

### 3.1 转移优先级

1. **写 fire 优先于同通道 pending 捕获。**
   `aw_pending_q <= (aw_pending_q | aw_hs) & ~wr_valid`；
   `w_pending_q  <= (w_pending_q  | w_hs)  & ~wr_valid`。
   只有 `aw_hs & ~wr_valid` 捕获 `awaddr_q`；只有 `w_hs & ~wr_valid` 捕获
   `wdata_q`/`wstrb_q`。因此同拍 AW+W、AW 先到、W 先到都不会丢或重复请求。
2. **B 置位优先于 B 清除。**
   `wr_valid` 要求 `~bvalid_q`，所以 `wr_valid` 与 `bvalid_q & bready` 不可能
   同沿成立；RTL 仍写成 `if (wr_valid) ... else if (bvalid_q & bready) ...`，
   把优先级显式化。
3. **READY 不依赖 VALID。**
   `awready`/`wready` 方程中没有 `awvalid`/`wvalid`。

---

## 4. 同周期与顺序到达的周期级行为

### 4.1 同拍 AW + W（`W_IDLE` → `W_B_PENDING`）

| 周期 | 事件 |
|---|---|
| T | `awvalid=wvalid=1`、`awready=wready=1`；`aw_hs=w_hs=1`；`aw_present=w_present=1`；`wr_valid=1`；`wr_addr=awaddr`、`wr_data=wdata`、`wr_strb=wstrb`。T 沿：`reg_block` 应用写副作用；`axi_lite_slave` 采 `wr_resp` 到 `bresp_q`，置 `bvalid_q=1`；`aw_pending_q=0`、`w_pending_q=0`。 |
| T+1 | `bvalid=1`、`bresp=wr_resp`；`awready=wready=0`；若 `bready=1`，T+1 沿完成 B 握手，`bvalid_q<=0`。 |
| T+2 | `bvalid=0`；`awready=wready=1`；可接受下一笔写。 |

- 同拍 AW+W 只产生一次 `wr_valid`；不会把 AW 或 W 再留成 pending。
- 如果 `bready=0`，T+1/T+2… 保持 `bvalid=1`、`bresp` 稳定，`awready=wready=0`。

### 4.2 AW 先到（`W_IDLE` → `W_AW_PENDING` → `W_B_PENDING`）

| 周期 | 事件 |
|---|---|
| T | `awvalid=1`、`wvalid=0`；`aw_hs=1`、`w_hs=0`；`wr_valid=0`；T 沿：`aw_pending_q<=1`、`awaddr_q<=awaddr`；T+1 起 `awready=0`、`wready=1`。 |
| T+1…T+k-1 | 保持 `aw_pending_q=1`；`awready=0`、`wready=1`；若 W 未到，`wr_valid=0`。主机保持 AW 的 VALID/载荷直到看到 `awready`；由于 `awready=0`，不会重复握手。 |
| T+k | `wvalid=1`；`w_hs=1`、`aw_hs=0`；`aw_present=1`（pending）、`w_present=1`；`wr_valid=1`；`wr_addr=awaddr_q`、`wr_data=wdata`、`wr_strb=wstrb`。T+k 沿：写副作用；`aw_pending_q<=0`、`w_pending_q<=0`；`bresp_q<=wr_resp`、`bvalid_q<=1`。 |
| T+k+1 | `bvalid=1`；`awready=wready=0`；若 `bready=1`，完成 B 握手。 |

### 4.3 W 先到（`W_IDLE` → `W_W_PENDING` → `W_B_PENDING`）

| 周期 | 事件 |
|---|---|
| T | `wvalid=1`、`awvalid=0`；`w_hs=1`、`aw_hs=0`；`wr_valid=0`；T 沿：`w_pending_q<=1`、`wdata_q<=wdata`、`wstrb_q<=wstrb`；T+1 起 `wready=0`、`awready=1`。 |
| T+1…T+k-1 | 保持 `w_pending_q=1`；`wready=0`、`awready=1`；`wr_valid=0`。 |
| T+k | `awvalid=1`；`aw_hs=1`、`w_hs=0`；`aw_present=1`、`w_present=1`（pending）；`wr_valid=1`；`wr_addr=awaddr`、`wr_data=wdata_q`、`wr_strb=wstrb_q`。T+k 沿：写副作用；`w_pending_q<=0`、`aw_pending_q<=0`；`bresp_q<=wr_resp`、`bvalid_q<=1`。 |
| T+k+1 | `bvalid=1`；`awready=wready=0`；若 `bready=1`，完成 B 握手。 |

### 4.4 B 反压

| 周期 | 事件 |
|---|---|
| T | `bvalid=1`、`bready=0`；`awready=wready=0`；`wr_valid=0`；`bresp` 保持。 |
| T+1…T+k-1 | 继续 hold；任何 `awvalid`/`wvalid` 都不被接受（READY=0）。 |
| T+k | `bready=1`；B 握手；T+k 沿 `bvalid_q<=0`。 |
| T+k+1 | `bvalid=0`；`awready=wready=1`；可接受下一笔。 |

### 4.5 写吞吐

- `bready=1` 且主机背靠背提供 AW/W：写副作用间隔 2 个 `aclk` 周期，
  0.5 writes/cycle。
- 原因：`bvalid=1` 的周期 `awready=wready=0`，新请求只能在 B 握手后的下一周期
  被接受；这是 1 outstanding 的必然结果，不是额外等待状态。
- AW-W skew 会降低主机受限吞吐，但不改变从设备 0.5 writes/cycle 的服务率。

---

## 5. 读通道

### 5.1 状态表

| 状态 | `rvalid_q` | `arready` | 含义 |
|---|---:|---:|---|
| `R_IDLE` | 0 | 1 | 空闲；AR 可接受。 |
| `R_PENDING` | 1 | 0 | R 有效；等待 `rready`。 |

### 5.2 组合输出与转移

```text
arready  = rst_ni & ~rvalid_q
ar_hs    = arvalid & arready
rd_valid = rst_ni & ar_hs & rd_ready
rd_addr  = araddr
```

| 当前状态 | 条件 | 下一状态 | 动作/输出 |
|---|---|---|---|
| `R_IDLE` | `~ar_hs` | `R_IDLE` | `arready=1`；`rd_valid=0`。 |
| `R_IDLE` | `ar_hs` | `R_PENDING` | `rd_valid=1`；`rd_addr=araddr`；`reg_block` 组合产生 `rd_data`/`rd_resp`；T 沿采 `rdata_q<=rd_data`、`rresp_q<=rd_resp`、`rvalid_q<=1`。 |
| `R_PENDING` | `~rready` | `R_PENDING` | hold `rvalid=1`、`rdata`/`rresp` 稳定；`arready=0`。 |
| `R_PENDING` | `rready` | `R_IDLE` | R 握手；`rvalid_q<=0`；下一拍 `arready=1`。 |
| 任意 | `rst_ni=0` | `R_IDLE` | 异步复位 `rvalid_q=0`、`rdata_q=0`、`rresp_q=0`。 |

- 读通道只有 1-bit 状态，没有非法编码。
- `rd_valid` 与 `rvalid_q & rready` 不可能同沿成立，因为 `arready` 在
  `rvalid_q=1` 时为 0。
- 读吞吐：`rready=1`、AR 背靠背时 0.5 reads/cycle；与写通道独立。

### 5.3 读捕获语义

- `rd_data` 在 AR 握手沿所在周期组合有效；`rdata_q` 在该沿采样。
- `rd_data` 只依赖 `rd_addr` 和当前寄存器状态，不依赖 `wr_valid`/`wr_data`/
  `wr_strb`/`rd_valid`。
- 同沿读写时，`rdata_q` 采到写副作用之前的旧值（read-before-write，见
  `microarch.md` §10）。

---

## 6. 输出分类（Moore / Mealy）

| 输出 | 类型 | 依赖 | 说明 |
|---|---|---|---|
| `awready` | 组合 Moore | `rst_ni`、`aw_pending_q`、`bvalid_q` | 不依赖 `awvalid`；内部复位期间为 0。 |
| `wready` | 组合 Moore | `rst_ni`、`w_pending_q`、`bvalid_q` | 不依赖 `wvalid`。 |
| `arready` | 组合 Moore | `rst_ni`、`rvalid_q` | 不依赖 `arvalid`。 |
| `bvalid` | 寄存器 Moore | `bvalid_q` | 不依赖 `bready`。 |
| `bresp` | 寄存器 Moore | `bresp_q` | `bvalid=1` 时稳定。 |
| `rvalid` | 寄存器 Moore | `rvalid_q` | 不依赖 `rready`。 |
| `rdata` | 寄存器 Moore | `rdata_q` | `rvalid=1` 时稳定。 |
| `rresp` | 寄存器 Moore | `rresp_q` | `rvalid=1` 时稳定。 |
| `wr_valid` | Mealy（内部） | flags、`awvalid`/`wvalid`、`wr_ready` | 同周期请求；在较晚握手沿为 1。 |
| `wr_addr`/`wr_data`/`wr_strb` | Mealy（内部） | flags、`awaddr`/`wdata`/`wstrb` | 选择捕获值或本拍输入。 |
| `rd_valid` | Mealy（内部） | `arvalid`、`arready`、`rd_ready` | 在 AR 握手沿为 1。 |
| `rd_addr` | Mealy（内部） | `araddr` | 等于 AR 地址。 |

顶层 AXI 输出都是 Moore（寄存器或 state-only 组合）；内部 `wr_*`/`rd_*` 是
Mealy 请求，但不直接出现在顶层，且不形成组合环。

---

## 7. 非法状态与恢复

### 7.1 非法组合

写通道的非法组合：

| 组合 | `aw_pending_q` | `w_pending_q` | `bvalid_q` | 为什么非法 |
|---|---:|---:|---:|---|
| `W_BOTH_PENDING` | 1 | 1 | 0 | 两个 pending 不能同时建立：AW 先到后，W 到达时 `wr_valid=1` 会直接消费，不会置 `w_pending_q`；B pending 时 READY=0，阻止新握手。 |
| `W_B_AW_PENDING` | 1 | 0 | 1 | `bvalid_q` 只由 `wr_valid` 置位，而 `wr_valid` 同沿清两个 pending；B pending 时 READY=0，不能再建立 pending。 |
| `W_B_W_PENDING` | 0 | 1 | 1 | 同上，对称。 |
| `W_B_BOTH_PENDING` | 1 | 1 | 1 | 同上。 |

读通道没有非法编码：`rvalid_q` 是 1 bit。

`reg_block` 的 IRQ 状态没有 FSM 编码：`armed_q`/`irq_status_q`/`ff2_q` 的每个 bit
独立，任意 4-bit 值都是合法状态；`arm_count_q` 是 2 位饱和计数器，合法值
0/1/2，值 3 不可达（`<2` 递增，否则保持）。若故障使 `arm_count_q=3`，`else`
分支按“已饱和”处理，继续 arming/保持，不会死锁；复位把它清回 0。

### 7.2 恢复策略

- **异步复位：** `rst_ni=0` 把所有 flags、载荷和 B/R 响应寄存器清 0，回到
  `W_IDLE`/`R_IDLE`；这是最终恢复路径。
- **非法写组合的自然 drain（不增加功能逻辑）：**
  - `110`（`W_BOTH_PENDING`）：`aw_present=w_present=1`，`bvalid_q=0`，下一拍
    `wr_valid=1`，用 `awaddr_q`/`wdata_q` 发一笔写并清两个 pending，进入
    `W_B_PENDING`。
  - `101`（`W_B_AW_PENDING`）：`bvalid_q=1` 时 READY=0，`aw_pending_q` 保持；
    B 握手后 `bvalid_q=0`，只剩 `aw_pending_q=1`，回到 `W_AW_PENDING`，等待 W。
    不会在 B 完成后的下一拍立即发写。
  - `011`（`W_B_W_PENDING`）：对称，B 握手后只剩 `w_pending_q=1`，回到
    `W_W_PENDING`，等待 AW；不会立即发写。
  - `111`（`W_B_BOTH_PENDING`）：B 握手后两个 pending 仍都存在，下一拍
    `wr_valid=1`，发一笔写并清两个 pending，进入 `W_B_PENDING`。
  - 以上状态在故障注入/SEU 下可能产生非预期的写，但都不会死锁；这不是协议
    正常路径。
- **不增加非法状态检测/纠错逻辑：** 本设计没有枚举状态，非法组合没有专门的
  “recovery state”；flags 的 next-state 方程天然把可 drain 的组合推向合法状态。
  S4/S6 用断言证明合法组合，不把非法组合当作功能路径。
- **如果 `bready`/`rready` 永远不为 1：** `B_PENDING`/`R_PENDING` 保持，这是
  主机背压，不是死锁；复位可以清除。

### 7.3 形式/断言钩子

合法状态不变量（`rst_ni=1` 时）：

```text
A1: !(aw_pending_q && w_pending_q)
A2: bvalid_q -> (!aw_pending_q && !w_pending_q)
A3: awready == (rst_ni && !aw_pending_q && !bvalid_q)
A4: wready  == (rst_ni && !w_pending_q  && !bvalid_q)
A5: arready == (rst_ni && !rvalid_q)
A6: !(bvalid_q && wr_valid)          // wr_valid 要求 !bvalid_q
A7: !(rvalid_q && rd_valid)          // rd_valid 要求 !rvalid_q
A8: bvalid_q -> $stable(bresp_q)     // 在 bready 前稳定；由 RTL 结构保证
A9: rvalid_q -> $stable(rdata_q) && $stable(rresp_q)
```

`A8`/`A9` 的 `$stable` 断言放在 TB/formal，不放进 RTL。`A1`/`A2` 证明非法组合
不可达；`A3`–`A7` 证明 READY/请求方程与文档一致。

---

## 8. 复位行为

| 条件 | 写通道 | 读通道 | 输出 |
|---|---|---|---|
| `aresetn=0` 或 `rst_ni=0` | `aw_pending_q=0`、`w_pending_q=0`、`bvalid_q=0`、载荷 0 | `rvalid_q=0`、载荷 0 | `awready=wready=arready=0`；`bvalid=rvalid=0`；`bresp=rresp=0`；`rdata=0`；`irq_o=0` |
| `rst_ni` 释放后空闲 | `W_IDLE` | `R_IDLE` | `awready=wready=arready=1`；`bvalid=rvalid=0` |
| 事务中 `aresetn` 拉低 | 放弃；不产生 B；状态丢弃 | 放弃；不产生 R；状态丢弃 | READY=0；主机在释放后重试 |

- 复位是异步置位、同步释放；复位期间不要求 `aclk` 翻转。
- 复位清除 IRQ 同步器、`ff2_q`、`arm_count_q`、`armed_q`；释放后重新 arming。
- 复位不产生未请求的 B/R；`bvalid_q`/`rvalid_q` 的复位值为 0。

---

## 9. 活性与死锁检查

- **写：** 若 AW 和 W 最终都握手，且 `bready` 最终为 1，则恰好产生一个 B；
  `W_IDLE` → (`W_AW_PENDING` | `W_W_PENDING`) → `W_B_PENDING` → `W_IDLE` 的
  每条路径都有出口。
- **读：** AR 握手后必到 `R_PENDING`；`rready` 为 1 后回 `R_IDLE`。
- **B/R 独立：** 写通道在 `W_B_PENDING` 时不阻止读通道接受 AR；读通道在
  `R_PENDING` 时不阻止写通道接受 AW/W。B 和 R 没有顺序保证。
- **无组合环：** `awready`/`wready`/`arready` 不依赖 VALID；`wr_valid` 依赖
  flags 和输入，不反馈到 READY；`reg_block` 的 `wr_ready`/`rd_ready` 恒为
  `rst_ni`。
- **背压不是死锁：** `bready`/`rready` 为 0 时保持 VALID/载荷，等待主机；复位
  可以随时清除。

---

## 10. 验证钩子（FSM 相关）

| 钩子 | 信号/断言 | 用途 |
|---|---|---|
| `VH-AXI-01` | `u_axi_slave.aw_pending_q`、`w_pending_q`、`bvalid_q`、`awready`、`wready`、`aw_hs`、`w_hs` | 写通道状态、READY 方程、1 outstanding。 |
| `VH-AXI-02` | `u_axi_slave.rvalid_q`、`arready`、`ar_hs`、`rd_valid` | 读通道状态和 AR 握手。 |
| `VH-AXI-03` | `bvalid`/`bresp` 稳定性、`rvalid`/`rdata`/`rresp` 稳定性、响应计数 | 协议不变量。 |
| `VH-AXI-04` | 同拍 AW+W、AW 先到、W 先到、B/R 反压的定向波形 | 顺序/并发覆盖。 |
| `VH-AXI-05` | `rst_ni`、READY/VALID/载荷复位窗口、事务中复位 | 复位行为。 |
| `VH-AXI-06` | `wr_valid` 与握手沿同周期、`bvalid` 下一周期、`rvalid` 下一周期 | 1-cycle 响应。 |

断言/覆盖的详细定义见 `coding_plan.md` §5；S4 负责把它们映射到 `VF-xxx` 和
must-pass 证据。
