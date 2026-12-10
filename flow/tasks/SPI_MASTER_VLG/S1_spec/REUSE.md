# S1 Spec Reuse Record: SPI_MASTER_VLG

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S1_spec` |
| Owner | `spec-modeler` |
| Reuse source task | `SPI_MASTER` |
| Reuse source stage | `SPI_MASTER/S1_spec` |
| Source baseline | G1-frozen `SPI_MASTER` S1 artifacts, revalidated at `SPI_MASTER` ACCEPT |
| This stage's gate | `G1` (pending human approval) |

## 1. Purpose

`SPI_MASTER_VLG` is the Verilog-2001 port of the signed-off `SPI_MASTER`
implementation. This stage exists to place the already-frozen S1 contract under
the new task and to record its provenance. It does not create a second
specification.

The four S1 artifacts below are byte-identical copies of the `SPI_MASTER`
S1 baseline. Their internal headers still name `SPI_MASTER`; this is
intentional, because changing those bytes would break the byte-identical reuse
guarantee. For `SPI_MASTER_VLG`, the copied files are the authoritative S1
contract.

## 2. Source approvals

### 2.1 `SPI_MASTER` G1 (spec freeze)

| Field | Value |
|---|---|
| Gate | `G1` |
| Status | `approved` |
| Gate record | `SPI_MASTER-G1-20261209-01` |
| Approved by | `G1-reviewer` |
| Approved at | `2026-12-09T07:25:42+00:00` |
| S1 manifest | `flow/tasks/SPI_MASTER/S1_spec/manifest.yaml`, version 10, status `approved`, `approved_by: G1-reviewer` |
| S1 manifest SHA-256 | `af9ab466f5d30b3c5d6af7234f4094bc2bd65c898879f99c231be97ad18068a1` |
| Gate file | `flow/tasks/SPI_MASTER/gates.yaml` |
| Gate file SHA-256 | `97c06a73ec3349ecfecaafd1959ad7b336d88704f167e8c7a57c251ecf3effc4` |

The gate note records a metadata-only correction of the `approved_by`
spelling (`Gl-reviewer` to `G1-reviewer`) on 2026-12-10; the approval decision
is unchanged.

### 2.2 `SPI_MASTER` ACCEPT (port dependency)

| Field | Value |
|---|---|
| Gate | `ACCEPT` |
| Status | `approved` |
| Approved by | `SPI reviewer` |
| Approved at | `2026-12-10T03:34:00+00:00` |
| S8 manifest SHA-256 | `69dd6ac2c59344dad86090d6e41b4274cb3462d157043bc7303c942db80cab80` |
| Gate file | `flow/tasks/SPI_MASTER/gates.yaml` |

This approval satisfies the `SPI_MASTER_VLG` dependency in `task.yaml` and
freezes the baseline that this port reuses.

## 3. Copied files

All copies were made with a byte copy and verified by comparing SHA-256 digests
before and after the copy. All four files are byte-identical.

| File | Source | Bytes | Source SHA-256 | Destination SHA-256 | Byte-identical |
|---|---|---:|---|---|---|
| `spec.md` | `flow/tasks/SPI_MASTER/S1_spec/spec.md` | 38593 | `6ca16ee650fa1d69318a9b2bbf2eb2589876ed7b2a34bb233648c36ca6eec5ea` | `6ca16ee650fa1d69318a9b2bbf2eb2589876ed7b2a34bb233648c36ca6eec5ea` | yes |
| `regmap.yaml` | `flow/tasks/SPI_MASTER/S1_spec/regmap.yaml` | 9131 | `a9165f759d9ebf6488d48ad9d4f9be10b3259583c681332e7b786025da3ef46c` | `a9165f759d9ebf6488d48ad9d4f9be10b3259583c681332e7b786025da3ef46c` | yes |
| `model.py` | `flow/tasks/SPI_MASTER/S1_spec/model.py` | 25403 | `7f81575c69a8b4c7c63c1ccb5ac91c134741ec476c247e14717fef494c13decc` | `7f81575c69a8b4c7c63c1ccb5ac91c134741ec476c247e14717fef494c13decc` | yes |
| `open_questions.md` | `flow/tasks/SPI_MASTER/S1_spec/open_questions.md` | 16638 | `8fece997d0ddb16434b5180d074a1c4660d8af630071ea17798a76533149f784` | `8fece997d0ddb16434b5180d074a1c4660d8af630071ea17798a76533149f784` | yes |

The copied `model.py` self-test was executed from the new location:
`python3 flow/tasks/SPI_MASTER_VLG/S1_spec/model.py` printed
`SPI_MASTER S1 model self-test: PASS`. The model remains transaction-level and
cycle-approximate, with the limits documented in its module docstring.

## 4. Reuse statement

No VLG-specific changes; the Verilog port must preserve the frozen interface,
register map, and behavior.

Consequences:

- The port uses the same module boundaries and the same signal names,
  directions, widths, clock/reset domains, and reset values as `spec.md` §2.
- The port implements the same register offsets, fields, access rules, reset
  values, reserved bits, and read/write side effects as `regmap.yaml`.
- The port implements the same behavior as requirements `F-001` through
  `F-048`, including timing, reset, error, and prohibited-behavior clauses.
- The TB uses the copied `model.py` transaction API as the scoreboard oracle;
  the SV and Verilog DUTs are compared against the same expected transactions.

## 5. What forces a return to G1

Any of the following is a G1 change for `SPI_MASTER_VLG` and must stop the port
until the human re-approves the specification:

1. Any interface change: signal name, direction, width, clock/reset domain,
   reset value, APB3 protocol rule, handshake invariant, or pin-level timing
   contract.
2. Any register-map change: offset, field, bit range, access type, reset value,
   reserved-bit behavior, read/write side effect, interrupt semantics, or FIFO
   access semantics.
3. Any change to the semantics, timing, error behavior, or prohibited behavior
   of a functional requirement (`F-xxx`), including the resolved `Q1`-`Q11`
   decisions.
4. Any change to the reference model's transaction API or expected transaction
   behavior that changes what the TB checks.
5. Any new feature, mode, interrupt source, register, or software-visible
   status bit.
6. A port that cannot meet the frozen behavior. The difference must be raised
   as a blocker; it must not be absorbed silently into the Verilog port.

Pure language translation that preserves the interface, register map, and
behavior does not require a new G1. Verilator/Icarus lint and Yosys synthesis
fixes that leave the contract unchanged also do not require a new G1; changes
that affect behavior or microarchitecture return to the responsible gate
(G2 or G3 as applicable).

## 6. Downstream reuse boundary

`SPI_MASTER_VLG` reuses the `SPI_MASTER` S2/S3/S4 artifacts as frozen
equivalents and does not produce a second specification or a second
verification plan. The S4 must-pass scope and seed lists apply unchanged to
both the SV and Verilog DUT builds.
