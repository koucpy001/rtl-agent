# Reference-function independence review (FP-026 / FP-016 / FP-017)

Status: PASS (reviewed against `S1_spec/spec.md`, `S1_spec/regmap.yaml`,
`S3_microarch/coding_plan.md`, and the property text in `S4_vplan/formal.yaml`).

The reference functions live in `gen_formal_harness.py` (source of truth) and
appear in the generated `formal_axi_lite_regfile_top.sv`:

| Function | Generated lines | Used by | Inputs |
| --- | --- | --- | --- |
| `f_wr_resp` | 261-273 | FP-026 | `addr[11:0]` |
| `f_rd_resp` | 275-281 | FP-026 | `addr[11:0]` |
| `f_rd_data` | 283-313 | FP-026 | `addr`, `scratch`, `scratch2`, `ctrl_enable`, `irq_status`, `irq_enable` |
| `f_merge_bytes` | 315-328 | FP-016/017 via `f_wr_effect` | `old_v`, `new_v`, `strb` |
| `f_wr_effect` | 330-360 | FP-016/017 | address, five state registers, `wr_data`, `wr_strb`, `rising` |
| `irq_rising_ref` | 255-256 | FP-016/017 | `irq_ff2_o`, `reg_ff2_q_o`, `armed_q_o` |

## 1. Source of truth and derivation

The functions are derived from the public register map, not from
`reg_block.sv`:

* Address map: eight 32-bit words at `0x000..0x01C`, word-aligned, high bits
  `addr[11:5]` zero.  Read data: ID `0x4158_494C` at 0, SCRATCH at 1, CTRL at 2,
  STATUS at 3, IRQ_STATUS at 4, IRQ_ENABLE at 5, SCRATCH2 at 6, VERSION
  `0x0001_0000` at 7.  Unmapped reads return 0.
* Write response: `DECERR (2'b11)` for unmapped/unaligned; `SLVERR (2'b10)` for
  mapped read-only words 0/3/7; `OKAY (2'b00)` for the writable words.
* Read response: `OKAY (2'b00)` for mapped/unaligned words, `DECERR (2'b11)`
  otherwise.
* STATUS bit 0 is CTRL enable; bit 1 is the masked interrupt
  `|(irq_status & irq_enable)`.  The reference computes this bit from the two
  state registers directly.
* Byte merge: each lane with `strb[b]=1` takes `data[8b+:8]`, otherwise the old
  state byte.  CTRL/IRQ_ENABLE use byte lane 0 only.  IRQ_STATUS uses the set-
  wins W1C equation `(old & ~clear) | rising` with
  `clear = strb[0] ? data[3:0] : 0`.
* `irq_rising_ref` is the spec equation `ff2 & ~ff2_q & armed`, not the RTL
  `irq_rising_o` output.

The functions use named constants and an explicit address `case`; they do not
reference `wr_resp`, `rd_data`, `rd_resp`, `wr_ok`, `wr_mapped`, `wr_ro`,
`irq_o`, `irq_rising_o`, or any RTL decode helper.  The only DUT signals passed
in are the request address/payload (`wr_addr_o`, `wr_data_o`, `wr_strb_o`,
`rd_addr_o`) and the register state (`scratch_q_o`, `scratch2_q_o`,
`ctrl_enable_q_o`, `irq_status_q_o`, `irq_enable_q_o`) that the plan's
`f_rd_data(rd_addr, state)` signature requires.

## 2. FP-026 comparison

```
assert (wr_resp_o  == ref_wr_resp);
assert (rd_data_o  == ref_rd_data);
assert (rd_resp_o  == ref_rd_resp);
```

`ref_wr_resp`/`ref_rd_data`/`ref_rd_resp` are the outputs of the independent
functions above.  The comparison therefore checks the RTL response/data against
a separately written spec model.  In particular, the STATUS read data no longer
inherits the RTL `irq_o`; it is computed from `irq_status & irq_enable`.  The
proof is `smtbmc`, mode `prove`, depth 8; see `FP-026.log`.

## 3. FP-016/FP-017 expected write effect

FP-016 and FP-017 need the value a T (or T+1) write leaves for a same-address
read.  `wr_effect_data` is produced by `f_wr_effect` from:

* the actual reg_block write request (`wr_addr_o`, `wr_data_o`, `wr_strb_o`),
  which is the transaction the read must observe; and
* the five state registers plus the spec-derived `irq_rising_ref`.

It does not read the RTL response or the updated state.  The byte-merge and
W1C/set-wins rules are re-implemented in `f_merge_bytes`/`f_wr_effect` from the
spec.  The only RTL-derived input is the request payload, which is the stimulus
side of the transaction, not the checked result.

FP-016 (`bmc`, depth 12) checks the T write is visible in the T+2 read;
FP-017 (`bmc`, depth 12) checks the T+1 write leaves the T+1 pre-edge value.
Both passed; see `FP-016.log` and `FP-017.log`.

## 4. What is intentionally shared with the DUT

* `scratch_q_o`, `scratch2_q_o`, `ctrl_enable_q_o`, `irq_status_q_o`,
  `irq_enable_q_o` are the state inputs named by the plan.  A reference read
  model must take the current register state; this is not the RTL read mux.
* `wr_addr_o`/`rd_addr_o` are the request addresses presented to the reg_block.
  Using the AXI pin instead would be wrong when an address was captured into
  `awaddr_q`/`araddr_q`; the plan's reference functions take the decode input,
  so this is the correct transaction-level input.
* `irq_ff2_o` and `reg_ff2_q_o` are observation points required to compute the
  spec edge equation independently of `irq_rising_o`.  The reference is the
  equation, not the RTL output.

## 5. Review result

- [x] Functions are written from the S1 spec/regmap, not copied from RTL.
- [x] No reference function takes an RTL response or decode output.
- [x] FP-026 uses `f_wr_resp`/`f_rd_data`/`f_rd_resp`.
- [x] FP-016/017 use `wr_effect_data` with a spec-derived rising term.
- [x] All three proofs pass with the plan's mode/depth/engine.
- [ ] Not claimed: the reference functions are not a second RTL implementation
  of the AXI slave; they model only the register-map responses and state
  effects listed above.
