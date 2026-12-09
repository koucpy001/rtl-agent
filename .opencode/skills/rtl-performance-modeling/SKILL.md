---
name: RTL Performance Modeling
description: Build a small Python model to estimate throughput, latency, utilization, and buffer requirements for architecture options. Use when architecture numbers need evidence.
---

# RTL Performance Modeling

## When to use

Architecture options differ in pipelining, buffering, parallelism, or
scheduling, and the choice needs numbers.

## Procedure

1. Define the model boundary: transaction-level or cycle-level. State the
   clock, units, and what is ignored.
2. Model the workload: request rate, burst length, backpressure distribution,
   and corner cases. Use deterministic traces plus a seeded random mode.
3. Model the structure: service rate, latency, buffer depth, arbitration, and
   stalls. Do not model RTL details that do not affect the decision.
4. Produce the metrics: throughput, latency (min/typ/max), utilization, and
   overflow/underflow risk.
5. Sweep the important parameters (FIFO depth, parallelism, clock ratio) and
   record the knee points.
6. Validate the model against a hand calculation or a simple limiting case.
7. State the assumptions that could invalidate the result.
8. Save the model and a short report under S2.

## Quality bar

- Units are explicit (cycles, bytes, transactions/s).
- The workload is stated, not implied.
- Results include the worst case, not only the average.
- A parameter sweep shows where the design becomes insensitive.
- The model is small enough to review and does not pretend to be RTL.

## Anti-patterns

- A model that assumes zero backpressure for a block that must handle it.
- Reporting only mean latency for a real-time interface.
- Fitting the model to the preferred option.
