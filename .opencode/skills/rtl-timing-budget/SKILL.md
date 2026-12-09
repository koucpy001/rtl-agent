---
name: RTL Timing Budget
description: Allocate combinational depth and pipeline cuts across module boundaries, with explicit assumptions. Use in microarchitecture and before RTL coding.
---

# RTL Timing Budget

## When to use

S3 defines the pipeline, or a timing miss requires a structural change.

## Procedure

1. Record the target clock, clock uncertainty, and the technology assumption.
   If there is no synthesis library, say the budget is relative, not STA.
2. List the likely critical paths: arithmetic, arbitration, memory read,
   multiplexing, CDC, and output logic.
3. Assign a budget to each path in nanoseconds or in logic levels. State
   whether the budget includes register setup/hold and routing.
4. Decide where pipeline cuts go. A cut changes latency and handshake
   behavior; record both.
5. Check that the sum of stage budgets plus interface budgets fits the clock
   period with margin.
6. Identify paths that need a special structure: carry-save, tree reduction,
   one-hot select, registered memory output, or handshake skid buffer.
7. List the assumptions that would invalidate the budget: clock frequency,
   library, fanout, memory latency, and tool effort.
8. Hand the budget to the RTL designer and the verification planner.

## Quality bar

- Every number has a unit and an assumption.
- The budget names the paths that are actually likely to be critical.
- Pipeline cuts include their latency/handshake cost.
- There is margin, and the margin is stated.
- No false precision from a tool that was not run.

## Outputs

`timing.md` with a path/budget table and a list of structural decisions.
