# Architecture exploration: TASK_ID

## 1. Requirements that drive architecture

List the few requirements that actually change the structure (throughput, latency, area, clocking, interface).

## 2. Design space

| Option | Structure | Throughput | Latency | Area estimate | Risk | Notes |
|---|---|---|---|---:|---|---|
| A | | | | | | |
| B | | | | | | |

Use `perf_model.py` or a spreadsheet for any number that is not obvious. State the assumptions behind every estimate.

## 3. Selection

- Chosen option:
- Why:
- Rejected options and why:
- What would make us revisit this decision:

## 4. Performance and resource budget

- Target clock:
- Target throughput:
- Buffer/FIFO sizing:
- Critical path guess:
- Power/area risks:

## 5. Risks and mitigations

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| | | | |

## 6. Handoff to microarchitecture

The microarchitect should be able to start from this document without re-reading the whole spec, but must still read `spec.md` for functional details.
