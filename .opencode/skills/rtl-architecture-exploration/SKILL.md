---
name: RTL Architecture Exploration
description: Compare credible RTL architecture options on throughput, latency, area, and risk, then record a decision. Use in S2 after the spec is frozen.
---

# RTL Architecture Exploration

## When to use

S2 starts, or a performance/area miss forces a structural decision.

## Procedure

1. Extract the drivers from the spec: throughput, latency, clocking,
   interfaces, buffering, testability, and power. Ignore requirements that do
   not change structure.
2. Define the workload used for comparison. Every option must be judged on the
   same workload.
3. Enumerate at least two credible options. For each, describe:
   - datapath/control structure;
   - throughput and latency estimate;
   - buffer/FIFO sizing;
   - resource cost (LUT/FF/RAM/DSP or equivalent);
   - critical path guess;
   - verification and integration risk.
4. Quantify with `perf_model.py` when a number is not obvious. Label estimates
   and assumptions.
5. Score the options against the drivers. Do not average away a hard
   requirement.
6. Select one. Write the rejected alternatives and the condition that would
   trigger a revisit.
7. Define the budget S3 must respect: latency, throughput, buffer sizes,
   pipeline cuts, and area ceiling.
8. Record risks and mitigations with owners.

## Quality bar

- At least one option is genuinely different, not a strawman.
- Numbers have units and assumptions.
- The chosen option is implementable in the agreed RTL subset and toolchain.
- The cost of verification is part of the decision.
- No RTL is written in this stage.

## Outputs

`architecture.md`, `decision.md`, optional `perf_model.py`, manifest evidence.
