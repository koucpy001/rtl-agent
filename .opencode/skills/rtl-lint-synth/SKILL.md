---
name: RTL Lint and Synthesis Check
description: Run Verilator lint and Yosys synthesis, triage warnings, and check for latches, multi-driver nets, and undriven logic. Use in S5 and S8.
---

# RTL Lint and Synthesis Check

## When to use

RTL is written, a module changes, or signoff needs static evidence.

## Commands

```bash
python -m rtlctl lint <task>
python -m rtlctl synth <task> --top <top_module>
```

The wrappers use the open-source toolchain from `scripts/env.sh`.

## Procedure

1. Run lint at `-Wall`. Treat errors as blocking. Do not add a global
   `-Wno-*` to make the report green.
2. Triage each warning:
   - real width/CDC/latch issue -> fix RTL;
   - false positive -> record the exact rule and reason in the manifest;
   - tool limitation -> record the tool version and workaround.
3. Run synthesis with the real top module. Check:
   - no inferred latches;
   - no multi-driver or undriven nets;
   - no combinational loops;
   - no unexpectedly huge logic from a width mistake;
   - FSM encoding is what you intended.
4. Compare the synthesis cell/area report with the S2 budget. A large gap is a
   design issue, not a tool issue.
5. Archive the command, tool version, and output summary in S8 evidence.
6. If synthesis fails because of an unsupported construct, fix the RTL or
   document the tool limitation; do not silently skip synthesis.

## Checklist

- [ ] Lint errors = 0.
- [ ] Every warning has a disposition.
- [ ] Synthesis completes for the real top.
- [ ] No latch, multi-driver, undriven, or combinational loop.
- [ ] Area/resource report is compared with the architecture budget.
- [ ] Tool versions are recorded.

## Red flags

- A blanket lint waiver added at the top of a file.
- Synthesis "passes" because the top module was not actually elaborated.
- A width warning dismissed without checking the truncation.
