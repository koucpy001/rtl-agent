---
name: RTL Clock Reset
description: Define clock domains, reset style, synchronization, and CDC/RDC strategy before RTL coding. Use when a block has multiple clocks, async resets, or domain crossings.
---

# RTL Clock Reset

## When to use

The design has more than one clock, an asynchronous reset, a reset crossing, or
a signal crossing between domains.

## Procedure

1. List every clock: name, frequency, source, and domain. Mark generated clocks
   and their relationship.
2. List every reset: source, polarity, assertion type, and which domains it
   affects.
3. Choose a reset style per domain: asynchronous assert / synchronous
   deassert, or fully synchronous. State why.
4. For every CDC, choose a structure:
   - single-bit level: two-flop synchronizer;
   - pulse/event: toggle handshake or pulse synchronizer;
   - bus: handshake, gray code, or async FIFO;
   - reset: reset synchronizer per domain.
5. Define the latency and throughput cost of each crossing.
6. Define RDC rules: no async reset crossing without a synchronizer; no
   combinational logic between synchronizer stages.
7. Define constraints: `set_false_path`, `set_max_delay`, or `set_clock_groups`
   as appropriate. Do not use false paths to hide a real CDC.
8. Add assertions/monitors for CDC protocol invariants where feasible.

## Checklist

- [ ] Every clock and reset is named and assigned to a domain.
- [ ] Every crossing has a chosen structure and a latency budget.
- [ ] Reset deassertion is synchronized in each domain.
- [ ] No multi-bit bus crosses without a gray/handshake/FIFO structure.
- [ ] Constraints match the implemented structure.
- [ ] CDC is not "handled" by a comment.

## Note for v1

The SPI Master pilot is single-clock. Still document the reset style and keep
the CDC section explicit so the template is reusable.
