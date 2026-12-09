---
name: RTL Coding
description: Implement synthesizable SystemVerilog from an approved microarchitecture with explicit widths, resets, FSMs, and lint-clean structure. Use in S5.
---

# RTL Coding

## When to use

S5 starts, or a module needs a rewrite after a microarchitecture change.

## Procedure

1. Read `coding_plan.md`, `microarch.md`, `fsm.md`, `timing.md`, and the
   approved spec/register map.
2. Implement module by module in the planned order. Keep the planned
   interfaces; if an interface cannot work, block and escalate instead of
   silently changing it.
3. Use a synthesizable SystemVerilog subset:
   - `always_ff` for sequential logic, `always_comb` for combinational logic;
   - no delays, no `initial` for design state, no dynamic arrays in hardware;
   - explicit widths and signedness;
   - parameters only where the spec requires configurability.
4. Reset every state element that affects behavior. Use the reset style from
   `rtl-clock-reset`.
5. Avoid latches: assign every combinational output on every path, or use a
   default. Avoid combinational loops and multiple drivers.
6. Implement FSMs with a clear next-state block and a registered state block.
   Add the illegal-state handling from `fsm.md`.
7. Add assertions or bind hooks only where planned. Keep synthesizable RTL
   free of simulation-only constructs.
8. Run `python -m rtlctl lint <task>` and fix errors. Triage warnings; record
   any waiver with a reason.
9. Update the S5 manifest with module list and evidence.

## Checklist

- [ ] Every module maps to `coding_plan.md`.
- [ ] Every output is driven in every legal configuration.
- [ ] No latch, no combinational loop, no multi-driver.
- [ ] Reset values match the spec/regmap.
- [ ] Widths and signedness are explicit at every boundary.
- [ ] No interface change without a gate.
- [ ] Lint is clean at `-Wall` with no blanket waiver.

## Common bugs

- A counter that wraps at the wrong value.
- A valid/ready path that drops a beat when the downstream stalls.
- A register field that resets to the wrong value.
- A case statement without a default that infers a latch.
