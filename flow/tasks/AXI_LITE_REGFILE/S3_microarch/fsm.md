# FSM 设计：AXI_LITE_REGFILE

| 字段 | 值 |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S3_microarch` |
| Gate | `G2` |
| Owner | `microarchitect` |
| Status | Ready for G2 review |
| Basis | `microarch.md`、`../S1_spec/spec.md`（F-001…F-057）、`../S2_arch/architecture.md` §8.2b/§8.6 |
| Companion artifacts | `microarch.md`、`timing.md`、`coding_plan.md`、`grill.md` |

本文档展开 `microarch.md` 的写通道/读通道控制。RTL 不使用枚举状态寄存器，而使用
标志位（flags）作为状态；本文档同时给出等价的 FSM 状态标签，便于评审、断言和
波形对照。固定 2-cycle 响应：写 T 副作用、T+1 stage-1、T+2 BVALID；读 T 地址、
T+1 数据采样、T+2 RVALID。

---

## 1. 设计选择：flags 而不是枚举 FSM

### 1.1 为什么用 flags

写通道的自然状态由以下标志组成：

- `aw_pending_q` / `w_pending_q`：AW/W 已握手、尚未被写事务消费；
- `wr_busy_q`：写通道从 T 覆盖到 B 握手；
- `bvalid_d1_q`：stage-1 one-cycle pulse；
- `bvalid_q`：output-stage BVALID。

读通道由 `rd_busy_q`、`rvalid_s1_q`、`rvalid_q` 组成。这些标志直接对应 AXI 通道
和 2-stage 流水线的“已捕获/已采样/已响应”状态，不需要额外的 `state_q` 枚举：

- `awready`/`wready`/`arready` 是 flags 的简单组合函数，天然满足“不依赖 VALID”。
- `wr_valid` 是 flags 与输入握手的组合函数；`rd_valid` 是 T+1 的寄存 pulse
  （`rvalid_s1_q`）。如果引入枚举状态，仍需要等价的组合译码，收益为零。
- 形式验证可以直接对 flags 的不变量（互斥、捕获/消费、pulse 宽度、busy 覆盖）
  写断言，不需要证明“枚举编码合法”。

### 1.2 等价状态标签

写通道：

| 标签 | `aw_pending_q` | `w_pending_q` | `wr_busy_q` | `bvalid_d1_q` | `bvalid_q` | 说明 |
|---|---:|---:|---:|---:|---:|---|
| `W_IDLE` | 0 | 0 | 0 | 0 | 0 | 空闲，AW/W 都可接受。 |
| `W_AW_PENDING` | 1 | 0 | 0 | 0 | 0 | AW 已捕获，等待 W。 |
| `W_W_PENDING` | 0 | 1 | 0 | 0 | 0 | W 已捕获，等待 AW。 |
| `W_B_DELAY` | 0 | 0 | 1 | 1 | 0 | T+1：stage-1 B 有效，BVALID 仍为 0。 |
| `W_B_PENDING` | 0 | 0 | 1 | 0 | 1 | T+2：BVALID/output stage 有效，等待 `bready`。 |
| `W_B_D1_AND_B` | 0 | 0 | 1 | 1 | 1 | **不可达**；pulse 与 output 同时有效。 |
| `W_BUSY_PENDING` | 1 或 0 | 1 或 0 | 1 | 0 或 1 | 0 或 1 | **不可达**；busy 与任一 pending 共存。 |

读通道：

| 标签 | `rd_busy_q` | `rvalid_s1_q` | `rvalid_q` | 说明 |
|---|---:|---:|---:|---|
| `R_IDLE` | 0 | 0 | 0 | 空闲，AR 可接受。 |
| `R_SAMPLE` | 1 | 1 | 0 | T+1：`rd_valid=1`，`rdata_s1` 组合 sample，RVALID 仍为 0。 |
| `R_PENDING` | 1 | 0 | 1 | T+2：RVALID/output stage 有效，等待 `rready`。 |
| `R_D1_AND_R` | 1 | 1 | 1 | **不可达**；pulse 与 output 同时有效。 |

标签只用于文档和断言；RTL 直接实现 flags，不增加 `state_q`。

---

## 2. 写通道状态表

| 状态 | `aw_pending_q` | `w_pending_q` | `wr_busy_q` | `bvalid_d1_q` | `bvalid_q` | `awready` | `wready` | 含义 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `W_IDLE` | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 空闲；AW/W 可同拍或任意顺序到达。 |
| `W_AW_PENDING` | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 已捕获 AW；等待 W。 |
| `W_W_PENDING` | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 已捕获 W；等待 AW。 |
| `W_B_DELAY` | 0 | 0 | 1 | 1 | 0 | 0 | 0 | T+1；BVALID 仍为 0。 |
| `W_B_PENDING` | 0 | 0 | 1 | 0 | 1 | 0 | 0 | T+2；BVALID=1，等待 `bready`。 |

`awready`/`wready` 的复位值：内部复位期间 `rst_ni=0`，两者为 0；释放后 `W_IDLE`
为 1。上表的 1/0 是 `rst_ni=1` 时的值。

### 2.1 写通道组合输出

```text
awready = rst_ni & ~aw_pending_q & ~wr_busy_q
wready  = rst_ni & ~w_pending_q  & ~wr_busy_q
aw_hs   = awvalid & awready
w_hs    = wvalid  & wready
b_hs    = bvalid_q & bready

aw_present = aw_pending_q | aw_hs
w_present  = w_pending_q  | w_hs
wr_valid   = rst_ni & aw_present & w_present & ~wr_busy_q & wr_ready
wr_addr    = aw_pending_q ? awaddr_q : awaddr
wr_data    = w_pending_q  ? wdata_q  : wdata
wr_strb    = w_pending_q  ? wstrb_q  : wstrb
```

**READY pending 选择：** 任务摘要用 `~aw_pending & ~w_pending` 简写；实现按每通道
解释：`awready` 只看 `aw_pending_q`，`wready` 只看 `w_pending_q`。如果两者都抑制
两个 pending，AW-first/W-first 会互相锁死，违反 `F-016`；S2 §8.7 的逐通道方程
是本设计的权威。

`wr_valid` 是 Mealy 输出（依赖输入）；`awready`/`wready` 是 state-only 组合输出
（组合 Moore，不依赖 VALID）。`bvalid` 是 output-stage 寄存器（Moore）；
`bvalid_d1_q` 是内部 one-cycle pulse，不是顶层输出。

---

## 3. 写通道转移表

下表覆盖所有合法状态和所有输入组合。`X` 表示不关心；`hold` 表示保持当前状态。
“T 沿”动作发生在进入 `W_B_DELAY` 的同一次时钟沿。

| 当前状态 | 条件 | 下一状态 | 动作/输出 |
|---|---|---|---|
| `W_IDLE` | `~aw_hs & ~w_hs` | `W_IDLE` | 无；`awready=wready=1`。 |
| `W_IDLE` | `aw_hs & ~w_hs` | `W_AW_PENDING` | `awaddr_q <= awaddr`；`aw_pending_q <= 1`；`wr_valid=0`。 |
| `W_IDLE` | `~aw_hs & w_hs` | `W_W_PENDING` | `wdata_q <= wdata`、`wstrb_q <= wstrb`；`w_pending_q <= 1`；`wr_valid=0`。 |
| `W_IDLE` | `aw_hs & w_hs` | `W_B_DELAY` | `wr_valid=1`；`wr_addr=awaddr`、`wr_data=wdata`、`wr_strb=wstrb`；T 沿：写副作用；`bresp_d1_q<=wr_resp`；`bvalid_d1_q<=1`；`wr_busy_q<=1`；两个 pending 0；`bvalid_q` 仍 0。 |
| `W_AW_PENDING` | `~w_hs` | `W_AW_PENDING` | hold；`awready=0`、`wready=1`；`wr_valid=0`。 |
| `W_AW_PENDING` | `w_hs` | `W_B_DELAY` | `wr_valid=1`；`wr_addr=awaddr_q`、`wr_data=wdata`、`wr_strb=wstrb`；T+k 沿：写副作用；`bresp_d1_q<=wr_resp`；`bvalid_d1_q<=1`；`wr_busy_q<=1`；`aw_pending_q<=0`；`bvalid_q` 仍 0。 |
| `W_W_PENDING` | `~aw_hs` | `W_W_PENDING` | hold；`awready=1`、`wready=0`；`wr_valid=0`。 |
| `W_W_PENDING` | `aw_hs` | `W_B_DELAY` | `wr_valid=1`；`wr_addr=awaddr`、`wr_data=wdata_q`、`wr_strb=wstrb_q`；T+k 沿：写副作用；`bresp_d1_q<=wr_resp`；`bvalid_d1_q<=1`；`wr_busy_q<=1`；`w_pending_q<=0`；`bvalid_q` 仍 0。 |
| `W_B_DELAY` | 无条件（T+1 沿） | `W_B_PENDING` | `bvalid_d1_q<=0`；`bvalid_q<=bvalid_d1_q`（1）；`bresp_q<=bresp_d1_q`；`wr_busy_q` 保持 1；T+1 周期 `bvalid=0`，T+2 起 `bvalid=1`。 |
| `W_B_PENDING` | `~bready` | `W_B_PENDING` | hold；`bvalid=1`、`bresp` 稳定；`awready=wready=0`；`wr_valid=0`；`wr_busy_q=1`。 |
| `W_B_PENDING` | `bready` | `W_IDLE` | B 握手；T+2 沿 `bvalid_q<=0`、`wr_busy_q<=0`；T+3 `awready=wready=1`。 |
| 任意非法 | `rst_ni=0` | `W_IDLE` | 异步复位所有 flags/载荷/流水线为 0。 |
| 任意非法 | `rst_ni=1` | 见 §7 | 自然 drain 或保持；不增加功能逻辑。 |

### 3.1 转移优先级

1. **写 fire 优先于同通道 pending 捕获。**
   `aw_pending_q <= (aw_pending_q | aw_hs) & ~wr_valid`；
   `w_pending_q  <= (w_pending_q  | w_hs)  & ~wr_valid`。
   只有 `aw_hs & ~wr_valid` 捕获 `awaddr_q`；只有 `w_hs & ~wr_valid` 捕获
   `wdata_q`/`wstrb_q`。因此同拍 AW+W、AW 先到、W 先到都不会丢或重复请求。
2. **B 置位优先于 B 清除。**
   `bvalid_d1_q` 与 `bvalid_q` 不在同一周期同时为 1；`bvalid_q` 只在
   `bvalid_d1_q=1` 时装载。`bvalid_q & bready` 在 `bvalid_d1_q=0` 时才清除。
   RTL 写成 `if (bvalid_d1_q) ... else if (b_hs) ...`，把优先级显式化。
3. **READY 不依赖 VALID。**
   `awready`/`wready` 方程中没有 `awvalid`/`wvalid`。

---

## 4. 写通道周期级行为

### 4.1 同拍 AW + W（`W_IDLE` → `W_B_DELAY` → `W_B_PENDING`）

| 周期 | 事件 |
|---|---|
| T | `awvalid=wvalid=1`、`awready=wready=1`；`aw_hs=w_hs=1`；`wr_valid=1`；`wr_addr=awaddr`、`wr_data=wdata`、`wr_strb=wstrb`。T 沿：`reg_block` 写副作用；`bresp_d1_q<=wr_resp`；`bvalid_d1_q<=1`；`wr_busy_q<=1`；`aw_pending_q=0`、`w_pending_q=0`；`bvalid=0`。 |
| T+1 | `bvalid_d1_q=1`、`bvalid=0`、`bresp=old`；`wr_busy_q=1`；`awready=wready=0`。T+1 沿：`bresp_q<=bresp_d1_q`、`bvalid_q<=bvalid_d1_q`；`bvalid_d1_q<=0`。 |
| T+2 | `bvalid=1`、`bresp` 稳定；若 `bready=1`，T+2 沿完成 B 握手，`bvalid_q<=0`、`wr_busy_q<=0`。 |
| T+3 | `bvalid=0`、`wr_busy_q=0`、`awready=wready=1`；可接受下一笔写。 |

- 同拍 AW+W 只产生一次 `wr_valid`；不会把 AW 或 W 再留成 pending。
- **T+1 没有 BVALID：** T+1 只有 `bvalid_d1_q=1`，顶层 `bvalid` 来自 `bvalid_q`，
  仍为 0。若把 `bvalid_d1_q` 接到 `bvalid`，会变成 1-cycle 响应，违反 `F-056`。
- 如果 `bready=0`，T+2/T+3… 保持 `bvalid=1`、`bresp` 稳定，`awready=wready=0`，
  `wr_busy_q=1`；B 握手后才进入 T+3 语义。

### 4.2 AW 先到（`W_IDLE` → `W_AW_PENDING` → `W_B_DELAY` → `W_B_PENDING`）

| 周期 | 事件 |
|---|---|
| T | `awvalid=1`、`wvalid=0`；`aw_hs=1`、`w_hs=0`；`wr_valid=0`；T 沿：`aw_pending_q<=1`、`awaddr_q<=awaddr`；T+1 起 `awready=0`、`wready=1`。 |
| T+1…T+k-1 | 保持 `aw_pending_q=1`；`awready=0`、`wready=1`；若 W 未到，`wr_valid=0`。主机保持 AW 的 VALID/载荷直到看到 `awready`；由于 `awready=0`，不会重复握手。 |
| T+k | `wvalid=1`；`w_hs=1`、`aw_hs=0`；`aw_present=1`（pending）、`w_present=1`；`wr_valid=1`；`wr_addr=awaddr_q`、`wr_data=wdata`、`wr_strb=wstrb`。T+k 沿：写副作用；`aw_pending_q<=0`、`w_pending_q<=0`；`bresp_d1_q<=wr_resp`、`bvalid_d1_q<=1`、`wr_busy_q<=1`。 |
| T+k+1 | `W_B_DELAY`：`bvalid=0`、`bvalid_d1_q=1`；T+k+1 沿 output stage 装载 `bvalid_q<=1`、`bresp_q<=bresp_d1_q`。 |
| T+k+2 | `W_B_PENDING`：`bvalid=1`、`bresp` 稳定；若 `bready=1`，B 握手；T+k+3 `awready=wready=1`。 |

### 4.3 W 先到（`W_IDLE` → `W_W_PENDING` → `W_B_DELAY` → `W_B_PENDING`）

| 周期 | 事件 |
|---|---|
| T | `wvalid=1`、`awvalid=0`；`w_hs=1`、`aw_hs=0`；`wr_valid=0`；T 沿：`w_pending_q<=1`、`wdata_q<=wdata`、`wstrb_q<=wstrb`；T+1 起 `wready=0`、`awready=1`。 |
| T+1…T+k-1 | 保持 `w_pending_q=1`；`wready=0`、`awready=1`；`wr_valid=0`。 |
| T+k | `awvalid=1`；`aw_hs=1`、`w_hs=0`；`aw_present=1`、`w_present=1`（pending）；`wr_valid=1`；`wr_addr=awaddr`、`wr_data=wdata_q`、`wr_strb=wstrb_q`。T+k 沿：写副作用；`w_pending_q<=0`、`aw_pending_q<=0`；`bresp_d1_q<=wr_resp`、`bvalid_d1_q<=1`、`wr_busy_q<=1`。 |
| T+k+1 | `W_B_DELAY`：`bvalid=0`、`bvalid_d1_q=1`；T+k+1 沿 output stage 装载 `bvalid_q<=1`、`bresp_q<=bresp_d1_q`。 |
| T+k+2 | `W_B_PENDING`：`bvalid=1`、`bresp` 稳定；若 `bready=1`，B 握手；T+k+3 `awready=wready=1`。 |

### 4.4 B 反压

| 周期 | 事件 |
|---|---|
| T+2 | `bvalid=1`、`bready=0`；`awready=wready=0`；`wr_busy_q=1`；`bresp` 保持。 |
| T+3…T+k-1 | 继续 hold；任何 `awvalid`/`wvalid` 都不被接受（READY=0）。 |
| T+k | `bready=1`；B 握手；T+k 沿 `bvalid_q<=0`、`wr_busy_q<=0`。 |
| T+k+1 | `bvalid=0`；`awready=wready=1`；可接受下一笔。 |

### 4.5 写吞吐

- `bready=1` 且主机背靠背提供 AW/W：写副作用间隔 3 个 `aclk` 周期，
  0.333 writes/cycle（每通道约 3 cycles/事务）。
- 原因：`wr_busy_q` 在 T+1、T+2 为 1，`awready=wready=0`；B 握手后下一拍
  （T+3）才接受新请求。这是 1 outstanding + 2-stage 流水的固定结果，不是额外
  等待状态。
- AW-W skew 会降低主机受限吞吐（`1/(skew+3)`），但不改变从设备 0.333 writes/cycle
  的服务率。

---

## 5. 读通道

### 5.1 状态表

| 状态 | `rd_busy_q` | `rvalid_s1_q` | `rvalid_q` | `arready` | 含义 |
|---|---:|---:|---:|---:|---|
| `R_IDLE` | 0 | 0 | 0 | 1 | 空闲；AR 可接受。 |
| `R_SAMPLE` | 1 | 1 | 0 | 0 | T+1：`rd_valid=1`，`rdata_s1` 组合 sample，RVALID 仍为 0。 |
| `R_PENDING` | 1 | 0 | 1 | 0 | T+2：RVALID=1，等待 `rready`。 |

### 5.2 组合输出与转移

```text
arready     = rst_ni & ~rd_busy_q
ar_hs       = arvalid & arready
r_hs        = rvalid_q & rready
rd_valid    = rvalid_s1_q
rd_addr     = araddr_q
rdata_s1    = rd_data          // T+1 combinational sample
rresp_s1    = rd_resp          // T+1 combinational sample
```

| 当前状态 | 条件 | 下一状态 | 动作/输出 |
|---|---|---|---|
| `R_IDLE` | `~ar_hs` | `R_IDLE` | `arready=1`；`rd_valid=0`。 |
| `R_IDLE` | `ar_hs` | `R_SAMPLE` | T 沿：`araddr_q<=araddr`；`rd_busy_q<=1`；`rvalid_s1_q<=1`；`rd_valid=0`（T 周期）；T+1 起 `rd_valid=1`、`rd_addr=araddr_q`。 |
| `R_SAMPLE` | 无条件（T+1 沿） | `R_PENDING` | T+1 周期 `rdata_s1=rd_data`、`rresp_s1=rd_resp`；T+1 沿 output stage 装载 `rdata_q<=rdata_s1`、`rresp_q<=rresp_s1`、`rvalid_q<=rvalid_s1_q`；`rvalid_s1_q<=0`；`rd_busy_q` 保持 1；T+1 周期 `rvalid=0`。 |
| `R_PENDING` | `~rready` | `R_PENDING` | hold `rvalid=1`、`rdata`/`rresp` 稳定；`arready=0`；`rd_busy_q=1`。 |
| `R_PENDING` | `rready` | `R_IDLE` | R 握手；T+2 沿 `rvalid_q<=0`、`rd_busy_q<=0`；T+3 `arready=1`。 |
| 任意 | `rst_ni=0` | `R_IDLE` | 异步复位 `rd_busy_q=0`、`araddr_q=0`、`rvalid_s1_q=0`、`rvalid_q=0`、`rdata_q=0`、`rresp_q=0`。 |

- 读通道 3 个状态；`rvalid_s1_q` 与 `rvalid_q` 不能同时为 1（pulse 与 output
  stage 分离）。
- `rd_valid` 与 `rvalid_q & rready` 不可能同沿成立，因为 `rvalid_s1_q` 在 T+1
  为 1 时 `rvalid_q=0`，且 `rd_busy_q` 阻止新 AR。
- 读吞吐：`rready=1`、AR 背靠背时 0.333 reads/cycle；与写通道独立。

### 5.3 读采样与 read-after-write

- AR 沿 T：捕获 `araddr_q`；T+1 用 `rd_addr=araddr_q` 组合产生 `rd_data`/
  `rd_resp`；`rdata_s1`/`rresp_s1` 是 T+1 stage-1 组合 sample。
- **T 的写对 T 的读可见：** 写副作用在 T 沿更新状态；T+1 读 mux 看到新状态，
  `rdata_s1` 采样到新值。
- **T+1 的写对该读不可见：** T+1 是数据采样沿；该沿的写副作用在 T+1 沿之后才
  更新状态，`rdata_s1` 采到 pre-edge 旧值。
- **同沿 W1C/IRQ set：** 在 T 更新对 T 的读可见；在 T+1 更新为 pre-edge，不改变
  该次读。
- **`STATUS` 读：** `STATUS[0]` 用 T+1 采样的 `CTRL.ENABLE`；`STATUS[1]` 用 T+1
  采样的 `irq_o`。
- `rd_data` 只依赖 `rd_addr` 和当前寄存器状态，不依赖 `wr_valid`/`wr_data`/
  `wr_strb`/`rd_valid`（见 `microarch.md` §10）。

---

## 6. 输出分类（Moore / Mealy）

| 输出 | 类型 | 依赖 | 说明 |
|---|---|---|---|
| `awready` | 组合 Moore | `rst_ni`、`aw_pending_q`、`wr_busy_q` | 不依赖 `awvalid`；内部复位期间为 0。 |
| `wready` | 组合 Moore | `rst_ni`、`w_pending_q`、`wr_busy_q` | 不依赖 `wvalid`。 |
| `arready` | 组合 Moore | `rst_ni`、`rd_busy_q` | 不依赖 `arvalid`。 |
| `bvalid` | 寄存器 Moore | `bvalid_q` | T+2 起为 1，不依赖 `bready`。 |
| `bresp` | 寄存器 Moore | `bresp_q` | `bvalid=1` 时稳定。 |
| `rvalid` | 寄存器 Moore | `rvalid_q` | T+2 起为 1，不依赖 `rready`。 |
| `rdata` | 寄存器 Moore | `rdata_q` | `rvalid=1` 时稳定。 |
| `rresp` | 寄存器 Moore | `rresp_q` | `rvalid=1` 时稳定。 |
| `wr_valid` | Mealy（内部） | flags、`awvalid`/`wvalid`、`wr_ready` | 同周期写请求；在较晚握手沿 T 为 1。 |
| `wr_addr`/`wr_data`/`wr_strb` | Mealy（内部） | flags、`awaddr`/`wdata`/`wstrb` | 选择捕获值或本拍输入。 |
| `rd_valid` | 寄存器 pulse（内部） | `rvalid_s1_q` | T+1 为 1；不是 `rvalid`，不得 alias 到顶层。 |
| `rd_addr` | 组合（内部） | `araddr_q` | T+1 读地址。 |

顶层 AXI 输出都是 Moore（寄存器或 state-only 组合）；内部 `wr_*` 是 Mealy 请求，
`rd_*` 是 T+1 的寄存/组合接口，不直接形成组合环。

---

## 7. 非法状态与恢复

### 7.1 非法/不可达组合

写通道：

| 组合 | 为什么非法 |
|---|---|
| `wr_busy_q=1` 且 `aw_pending_q=1` 或 `w_pending_q=1` | busy 只由 fire 置位，而 fire 同沿清 pending；busy 期间 READY=0，不能再建立 pending。 |
| `bvalid_d1_q=1` 且 `bvalid_q=1` | `bvalid_d1_q` 只在 T+1 为 1；`bvalid_q` 在 T+1 沿装载、T+2 才为 1；二者不同拍。 |
| `bvalid_d1_q=1` 且 `bvalid_d1_q` 保持超过 1 拍 | `bvalid_d1_q <= wr_valid`；busy/pending 阻止第二个 `wr_valid`，因此 pulse 只宽 1 拍。 |
| `bvalid_q=1` 且 `wr_busy_q=0` | `bvalid_q` 只在 busy 窗口内由 output stage 装载；busy 从 T 覆盖到 B 握手。 |
| `aw_pending_q=1` 且 `w_pending_q=1` | AW 先到后，W 到达时 `wr_valid=1` 直接消费，不会置 `w_pending_q`；反之亦然。 |

读通道：

| 组合 | 为什么非法 |
|---|---|
| `rvalid_s1_q=1` 且 `rvalid_q=1` | pulse 在 T+1；`rvalid_q` 在 T+1 沿装载、T+2 才为 1；二者不同拍。 |
| `rvalid_s1_q` 保持超过 1 拍 | `rvalid_s1_q <= ar_hs`；`rd_busy_q` 在 T+1/T+2 为 1，阻止第二个 `ar_hs`。 |
| `rd_busy_q=0` 且 `rvalid_s1_q=1` | `rvalid_s1_q` 只在 AR T 后为 1，`rd_busy_q` 同沿置 1。 |
| `rvalid_q=1` 且 `rd_busy_q=0` | `rvalid_q` 只在 busy 窗口内由 output stage 装载；busy 从 T 覆盖到 R 握手。 |

`reg_block` 的 IRQ 状态没有 FSM 编码：`armed_q`/`irq_status_q`/`ff2_q` 的每个 bit
独立，任意 4-bit 值都是合法状态；`arm_count_q` 是 2 位饱和计数器，合法值
0/1/2，值 3 不可达（`<2` 递增，否则保持）。若故障使 `arm_count_q=3`，`else`
分支按“已饱和”处理，继续 arming/保持，不会死锁；复位把它清回 0。

### 7.2 恢复策略

- **异步复位：** `rst_ni=0` 把所有 flags、载荷、busy、stage-1 和 output-stage
  寄存器清 0，回到 `W_IDLE`/`R_IDLE`；这是最终恢复路径。
- **写 busy+pending 非法组合：** busy 期间 READY=0，pending 保持；若
  `bvalid_q=1`，B 握手后 busy 清 0，pending 回到对应的等待/drain 行为：只有
  一个 pending 时等 counterpart，两个 pending 都在时下一拍 `wr_valid=1` 发一笔
  写并清 pending。若 busy 在 `bvalid_q=0` 时被故障置 1，没有 B 握手可清 busy，
  只有 `rst_ni=0` 能恢复；这是故障注入/SEU 路径，不是协议正常路径。
- **读 busy 卡住：** 若 `rd_busy_q=1` 但 `rvalid_q=0`（且无 R 握手），`arready=0`，
  只有 `rst_ni=0` 能恢复；这是故障注入/SEU 路径，不是协议正常路径。
- **pulse 与 output 同时有效（`bvalid_d1_q & bvalid_q`）：** output stage 的
  `if (bvalid_d1_q)` 分支优先装载 `bvalid_q=1`；下一拍 `bvalid_d1_q` 清 0，B 握手
  后 `bvalid_q` 清 0。不会死锁；可能把 BVALID 多保持一拍。
- **不增加非法状态检测/纠错逻辑：** 本设计没有枚举状态，非法组合没有专门的
  “recovery state”；flags 的 next-state 方程和 pulse/busy 结构天然把可 drain 的
  组合推向合法状态。S4/S6 用断言证明合法组合，不把非法组合当作功能路径。
- **如果 `bready`/`rready` 永远不为 1：** `W_B_PENDING`/`R_PENDING` 保持，这是
  主机背压，不是死锁；复位可以清除。

### 7.3 形式/断言钩子

合法状态不变量（`rst_ni=1` 时）：

```text
A1: !(aw_pending_q && w_pending_q)
A2: wr_busy_q -> (!aw_pending_q && !w_pending_q)
A3: !(bvalid_d1_q && bvalid_q)
A4: !(rvalid_s1_q && rvalid_q)
A5: bvalid_d1_q -> wr_busy_q
A5b: bvalid_q -> wr_busy_q
A6: rvalid_s1_q -> rd_busy_q
A6b: rvalid_q -> rd_busy_q
A7: awready == (rst_ni && !aw_pending_q && !wr_busy_q)
A8: wready  == (rst_ni && !w_pending_q  && !wr_busy_q)
A9: arready == (rst_ni && !rd_busy_q)
A10: !(bvalid_q && bvalid_d1_q)       // output stage 不与 pulse 同沿装载
A11: bvalid_q -> $stable(bresp_q)     // 在 bready 前稳定
A12: rvalid_q -> $stable(rdata_q) && $stable(rresp_q)
A13: bvalid_d1_q |-> ##1 !bvalid_d1_q  // one-cycle pulse
A14: rvalid_s1_q |-> ##1 !rvalid_s1_q  // one-cycle pulse
```

`A11`/`A12` 的 `$stable` 断言放在 TB/formal，不放进 RTL。`A1`–`A6` 证明非法组合
不可达；`A7`–`A9` 证明 READY 方程；`A13`/`A14` 证明 pulse 不保持。

---

## 8. 复位行为

| 条件 | 写通道 | 读通道 | 输出 |
|---|---|---|---|
| `aresetn=0` 或 `rst_ni=0` | `aw_pending_q=0`、`w_pending_q=0`、`wr_busy_q=0`、`bvalid_d1_q=0`、`bvalid_q=0`、载荷 0 | `rd_busy_q=0`、`araddr_q=0`、`rvalid_s1_q=0`、`rvalid_q=0`、载荷 0 | `awready=wready=arready=0`；`bvalid=rvalid=0`；`bresp=rresp=0`；`rdata=0`；`irq_o=0` |
| `rst_ni` 释放后空闲 | `W_IDLE` | `R_IDLE` | `awready=wready=arready=1`；`bvalid=rvalid=0` |
| 事务中 `aresetn` 拉低 | 放弃；不产生 B；pending/busy/stage-1/output 丢弃 | 放弃；不产生 R；地址/pulse/output 丢弃 | READY=0；主机在释放后重试 |

- 复位是异步置位、同步释放；复位期间不要求 `aclk` 翻转。
- 复位清除 IRQ 同步器、`ff2_q`、`arm_count_q`、`armed_q`；释放后重新 arming。
- 复位不产生未请求/陈旧 B/R；`bvalid_q`/`rvalid_q` 和所有流水线寄存器复位为 0。
- `rdata_s1`/`rresp_s1` 是组合 sample，不是 flop；复位期间不会被 output stage
  装载（`rvalid_s1_q=0`）。

---

## 9. 活性与死锁检查

- **写：** 若 AW 和 W 最终都握手，且 `bready` 最终为 1，则恰好产生一个 B；
  `W_IDLE` → (`W_AW_PENDING` | `W_W_PENDING`) → `W_B_DELAY` → `W_B_PENDING` →
  `W_IDLE` 的每条路径都有出口。
- **读：** AR 握手后必到 `R_SAMPLE` → `R_PENDING`；`rready` 为 1 后回 `R_IDLE`。
- **B/R 独立：** 写通道在 `W_B_DELAY`/`W_B_PENDING` 时不阻止读通道接受 AR；
  读通道在 `R_SAMPLE`/`R_PENDING` 时不阻止写通道接受 AW/W。B 和 R 没有顺序保证。
- **无组合环：** `awready`/`wready`/`arready` 不依赖 VALID；`wr_valid` 依赖
  flags 和输入，不反馈到 READY；`reg_block` 的 `wr_ready`/`rd_ready` 恒为
  `rst_ni`；`rdata_s1`/`rresp_s1` 只依赖读 mux。
- **背压不是死锁：** `bready`/`rready` 为 0 时保持 VALID/载荷，等待主机；复位
  可以随时清除。
- **吞吐：** 每通道 0.333，1W+1R 聚合 0.667；T+3 下一请求。

---

## 10. 验证钩子（FSM 相关）

| 钩子 | 信号/断言 | 用途 |
|---|---|---|
| `VH-AXI-01` | `u_axi_slave.aw_pending_q`、`w_pending_q`、`wr_busy_q`、`bvalid_d1_q`、`bvalid_q`、`awready`、`wready`、`aw_hs`、`w_hs` | 写通道状态、READY/busy、1 outstanding。 |
| `VH-AXI-02` | `u_axi_slave.rd_busy_q`、`araddr_q`、`rvalid_s1_q`、`rvalid_q`、`arready`、`ar_hs`、`rd_valid` | 读通道状态/AR 握手/采样。 |
| `VH-AXI-03` | `bvalid`/`bresp` 稳定、`rvalid`/`rdata`/`rresp` 稳定、响应计数 | 协议不变量。 |
| `VH-AXI-04` | 同拍 AW+W、AW 先到、W 先到、B/R 反压的定向波形 | 顺序/并发覆盖。 |
| `VH-AXI-05` | `rst_ni`、READY/VALID/载荷复位窗口、事务中复位、流水线复位 | 复位行为。 |
| `VH-AXI-06` | 写 T→T+2、读 T→T+1 数据→T+2 RVALID；T+1 无 B/R | 2-cycle 响应。 |
| `VH-AXI-07` | `bvalid_d1_q`/`rvalid_s1_q` one-cycle pulse、`bvalid_q`/`rvalid_q` output stage、no alias | 流水线阶段。 |
| `VH-AXI-08` | T 写对 T+1 采样可见；T+1 写 pre-edge；W1C/IRQ/STATUS 同理 | read-after-write。 |
| `VH-AXI-09` | `wr_busy_q`/`rd_busy_q` 覆盖 T→B/R 握手；T+3 下一请求；0.333/0.667 | busy/吞吐。 |

断言/覆盖的详细定义见 `coding_plan.md` §5；S4 负责把它们映射到 `VF-xxx` 和
must-pass 证据。
