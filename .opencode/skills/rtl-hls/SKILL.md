---
name: RTL HLS Path
description: Decide whether HLS fits, define the interface/pragma contract, and plan co-simulation before generating RTL. Use when S0 classifies a task as HLS or a block is a good HLS candidate.
---

# RTL HLS Path

## When to use

The task is classified `hls`, or a regular datapath block might benefit from
high-level synthesis.

## Fit check

Use HLS when:

- the datapath is regular and loop-based;
- the interface is a standard memory/stream handshake;
- design-space exploration (unroll, pipeline) is the main value;
- the team can reproduce the exact tool version.

Do not use HLS when:

- control is irregular or protocol-heavy;
- the interface timing is the hard part;
- the tool cannot meet the latency/throughput target without manual RTL;
- the generated RTL cannot be reviewed or verified like hand-written RTL.

## Procedure

1. Write `hls/plan.md`: source language, top function, clock/reset, target
   latency/throughput, and the reason HLS wins.
2. Write `hls/interface.md`: port mapping, handshake, memory interfaces, and
   parameters. It must match S1/S3 exactly.
3. Write `hls/pragmas.md`: pipeline, unroll, array partition, data width, and
   tool-specific directives. Mark which are portable.
4. Define fixed-width types. C++ `int` is not a hardware width; overflow and
   rounding must be explicit.
5. Define the C++ testbench and the RTL co-simulation comparison: same
   stimulus, same expected outputs, mismatch reporting.
6. Record the exact tool version, license, and command. v1 stops at a reviewed
   contract; do not claim generated RTL exists.
7. When RTL is generated, treat it as a new RTL source: lint, synthesis,
   formal, and the same vplan apply.

## Quality bar

- The interface contract is identical to the hand-written path.
- Bit widths and overflow are explicit.
- The pragma set has a rationale, not cargo cult.
- Co-simulation catches arithmetic and latency differences.
- Tool version and reproducibility are recorded.

## Anti-patterns

- "The tool will figure out the interface."
- Comparing C++ behavior with RTL using different rounding.
- Accepting generated RTL without lint or review.
