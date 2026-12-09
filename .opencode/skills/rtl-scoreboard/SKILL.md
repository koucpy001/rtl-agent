---
name: RTL Scoreboard
description: Compare DUT transactions against the reference model with ordering, backpressure, and error handling. Use in S6 whenever outputs are checked.
---

# RTL Scoreboard

## When to use

The TB needs self-checking behavior, or a mismatch report is hard to interpret.

## Procedure

1. Define the transaction boundary: what constitutes one input and one output
   transaction. Include byte enables, strobes, and error responses.
2. Feed the same stimulus to the DUT and the reference model. Do not let the
   model observe DUT outputs to "predict" them.
3. Queue expected outputs in order. For protocols with reordering, define the
   matching key explicitly.
4. Compare at the correct observation point (after the handshake, not before).
   Ignore don't-care cycles that the spec allows.
5. On mismatch, report: test ID, seed, simulation time, expected transaction,
   actual transaction, and the recent input history.
6. Handle expected errors: an error response is still a transaction and must
   be checked.
7. Handle end-of-test: no expected transactions may remain; no unexpected
   output may be silently dropped.
8. Add a coverage hook for checked transaction types so unchecked paths are
   visible.

## Quality bar

- The scoreboard can fail; it is not a print-only monitor.
- Expected and actual are compared field by field, with widths.
- Ordering rules come from the spec, not from convenience.
- Backpressure does not hide a dropped or duplicated beat.
- Every mismatch is reproducible from the seed.

## Anti-patterns

- Comparing only the final checksum, not the individual transactions.
- Letting the model read DUT state to compute the expected value.
- Treating a timeout as a pass because no mismatch was printed.
