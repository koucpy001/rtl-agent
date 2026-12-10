# S3 Microarchitecture Reuse Record: SPI_MASTER_VLG

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S3_microarch` |
| Owner | `microarchitect` |
| Reuse source task | `SPI_MASTER` |
| Reuse source stage | `SPI_MASTER/S3_microarch` |
| Source baseline | G2-approved and ACCEPT-frozen `SPI_MASTER` S3 artifacts |
| This stage's gate | `G2` (pending human approval) |

## 1. Purpose

`SPI_MASTER_VLG` is the Verilog-2001 port of the signed-off `SPI_MASTER`
implementation. This stage exists to place the already-frozen S3 microarchitecture
under the new task and to record its provenance. It does not create a second
microarchitecture.

The four S3 artifacts below are byte-identical copies of the `SPI_MASTER`
S3 baseline. Their internal headers still name `SPI_MASTER`; this is intentional,
because changing those bytes would break the byte-identical reuse guarantee. For
`SPI_MASTER_VLG`, the copied files are the authoritative G2 contract.

## 2. Source approvals

### 2.1 `SPI_MASTER` G2 (microarchitecture freeze)

| Field | Value |
|---|---|
| Gate | `G2` |
| Status | `approved` |
| Gate record | `SPI_MASTER-G2-20261209-01` |
| Gate note | `microarchitecture review accepted` |
| Approved by | `G2-reviewer` |
| Approved at | `2026-12-09T09:21:02+00:00` |
| S3 manifest SHA-256 | `70212012ab2a7984c2db27df3afd0fc699dba784aaef344b78d80209911a4256` |
| Gate file | `flow/tasks/SPI_MASTER/gates.yaml` |
| Gate file SHA-256 | `97c06a73ec3349ecfecaafd1959ad7b336d88704f167e8c7a57c251ecf3effc4` |

### 2.2 `SPI_MASTER` ACCEPT (port dependency)

| Field | Value |
|---|---|
| Gate | `ACCEPT` |
| Status | `approved` |
| Approved by | `SPI reviewer` |
| Approved at | `2026-12-10T03:34:00+00:00` |
| S8 manifest SHA-256 | `69dd6ac2c59344dad86090d6e41b4274cb3462d157043bc7303c942db80cab80` |

This approval satisfies the `SPI_MASTER_VLG` dependency in `task.yaml` and
freezes the baseline that this port reuses. The microarchitecture is therefore
reused after a signed-off implementation, not from a moving target.

## 3. G2 review items and P6b disposition

The accepted dispositions are recorded in
`flow/tasks/SPI_MASTER/S3_microarch/g2_disposition.md`
(SHA-256 `9fb5bb21e3d609d4e85a02595c70fe2c07b904fae75c1b9b3a94732e135ba147`):

- `G2-R1` APB write priority at a frame boundary.
- `G2-R2` CPOL change at an ACTIVE boundary (software constraint).
- `G2-R3` Two-flop reset synchronizer and deassert latency.
- `G2-R4` FIFO data arrays reset to 0.
- `G2-R5` `TX_DATA` push at an ACTIVE boundary with an empty FIFO.
- `G2-R6` Registered interrupt flags and IRQ latency.
- `G2-R7` CPHA=1 first-bit drive at edge 0.
- `G2-R8` `BUSY`/CS/latched CPOL behavior during `CS_HOLD`.
- `P6b` Timing-budget clarification: P6a flag-to-IRQ is 2 levels; P6b
  event-to-flag is 4-5 levels. No RTL change.

These dispositions apply unchanged to `SPI_MASTER_VLG`. The Verilog port must
implement the same boundary ordering, reset release timing, FIFO policy, and
`CS_HOLD` behavior.

## 4. Copied files

All copies were made as byte copies and verified by comparing SHA-256 digests.
All four files are byte-identical to the `SPI_MASTER` source.

| File | Source | Source SHA-256 | Destination SHA-256 | Byte-identical |
|---|---|---|---|---|
| `microarch.md` | `flow/tasks/SPI_MASTER/S3_microarch/microarch.md` | `c8612726b9cf44679e24eba427e2d29f0f9a34c9262fa0dac8edbf65e30293c8` | `c8612726b9cf44679e24eba427e2d29f0f9a34c9262fa0dac8edbf65e30293c8` | yes |
| `fsm.md` | `flow/tasks/SPI_MASTER/S3_microarch/fsm.md` | `f64f54fb62581346b9831a77537d3722695746a26dd7cd64d79765647b9ded25` | `f64f54fb62581346b9831a77537d3722695746a26dd7cd64d79765647b9ded25` | yes |
| `timing.md` | `flow/tasks/SPI_MASTER/S3_microarch/timing.md` | `e0df66bc674b2235c0cfbbb69da95a8eef0b77ed95fb8f218d045a832578d67f` | `e0df66bc674b2235c0cfbbb69da95a8eef0b77ed95fb8f218d045a832578d67f` | yes |
| `coding_plan.md` | `flow/tasks/SPI_MASTER/S3_microarch/coding_plan.md` | `f8a61723caaa704af35f82870b7d4eac2f5562d721ca13fb339a1f40c4efb706` | `f8a61723caaa704af35f82870b7d4eac2f5562d721ca13fb339a1f40c4efb706` | yes |

## 5. Reuse statement

No VLG-specific microarchitecture change; the port preserves FSMs, reset behavior, FIFO policy, and timing.

Consequences:

- The port uses the same five modules, module boundaries, ports, widths, and
  internal signal names as `microarch.md` sections 1.3, 4, and 11.2.
- The port implements the same frame FSM (`IDLE`, `ACTIVE`, `CS_HOLD`, illegal
  `2'b11` recovery) and the same SCLK edge table as `fsm.md`.
- The port implements the same two-flop reset synchronizer, asynchronous
  assertion, synchronous deassertion, and reset values as `microarch.md`
  section 9 and `coding_plan.md` section 4.
- The port implements the same 16x8 circular FIFO policy: 4-bit pointers,
  5-bit exact level, pre-cycle push/pop qualification, no bypass, no flush, and
  reset-to-zero data arrays.
- The port keeps the same P1-P6 timing intent and the same 50 MHz single-clock
  target as `timing.md`. The 385 FF target is unchanged. The copied timing
  numbers remain estimates; S5/S8 must report actual Verilog synthesis/timing
  evidence.
- The Verilog-2001 translation may change syntax only (for example `always_ff`
  to `always @(posedge PCLK or negedge rst_sync_n)`, `logic` to `reg`/`wire`,
  and `always_comb` to `always @*`). It must not change behavior, state
  encoding, counter reload rules, or side-effect timing.

## 6. What would force a return to G2

Any of the following is a G2 change for `SPI_MASTER_VLG` and must stop the port
until the microarchitecture is re-approved:

1. Any module boundary or partition change: adding, removing, splitting, or
   merging a module, or moving a function between modules.
2. Any change to an internal module interface: signal name, direction, width,
   parameter, reset value, or valid/ready-style qualification.
3. Any timing change: a new pipeline cut, a changed P1-P6 budget, a changed
   clock target, or a fallback from `timing.md` section 6 implemented in the
   port.
4. Any FSM change: state encoding, transition, output type (Moore/Mealy),
   illegal-state recovery, or entry/exit condition.
5. Any FIFO policy change: depth, pointer/level width, same-cycle push/pop
   ordering, overflow/underflow behavior, or flush behavior.
6. Any reset strategy change: synchronizer depth, assertion/deassertion style,
   reset fanout, or reset value.
7. Any change to the G2-R1..G2-R8 or P6b dispositions, including a different
   boundary arbitration or IRQ latency.
8. Any change that makes the Verilog port's observable behavior differ from
   the `SPI_MASTER` RTL in a way not explained by language syntax.

An interface or register-map change is a G1 change and must return to G1 before
G2, per `microarch.md` INV-11. A change to the must-pass verification scope is a
G3 change.

## 7. Downstream reuse boundary

`SPI_MASTER_VLG` reuses the `SPI_MASTER` S1/S2/S3/S4 artifacts as frozen
equivalents and does not produce a second specification, microarchitecture, or
verification plan. The S4 must-pass scope and seed lists apply unchanged to both
the SV and Verilog DUT builds. The S5 coding plan still targets the same
five-module partition and signal names; the Verilog-2001 file extension and
source list are selected by the S5/TB build profile, not by this reuse record.
