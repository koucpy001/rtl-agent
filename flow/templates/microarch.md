# Microarchitecture: TASK_ID

## 1. Block diagram

Describe the datapath and control partition. Include clock and reset boundaries.

## 2. Interfaces

| Interface | Direction | Protocol | Clock | Reset | Notes |
|---|---|---|---|---|---|
| | | | | | |

## 3. State machines

List every FSM, its states, transitions, illegal states, and recovery behavior.

## 4. Datapath

- Widths and alignment:
- Pipelining:
- Buffers/FIFOs:
- Arithmetic corner cases:
- Byte enables / masking:

## 5. Timing budget

| Path | Start | End | Budget | Assumption |
|---|---|---|---:|---|
| | | | | |

## 6. Clocking and reset

- Clock domains:
- CDC strategy (if any):
- Reset style and synchronization:
- Reset values that matter:

## 7. Coding plan

Map each module to a file and an owner. Keep modules small enough to lint and verify independently.

| Module | File | Responsibility | Depends on |
|---|---|---|---|
| | | | |

## 8. Verification hooks

List the internal signals, assertions, and coverage points the TB engineer will need. If a signal must be exposed for verification, say so here before RTL is written.
