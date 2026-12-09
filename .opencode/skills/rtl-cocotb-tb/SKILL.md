---
name: RTL Cocotb Testbench
description: Build a cocotb testbench with clock/reset, bus drivers, monitors, seeds, and a Makefile compatible with Verilator and Icarus. Use in S6.
---

# RTL Cocotb Testbench

## When to use

S6 starts, or a new interface/mode needs testbench support.

## Structure

```text
S6_tb/
  tb/
    conftest.py
    test_<block>.py
    drivers/
    monitors/
    scoreboard.py
    coverpoints.py
  sim/
    Makefile
  formal/
    <property>.sby
```

## Procedure

1. Read the verification plan and the RTL interface. Do not infer interface
   behavior from RTL internals.
2. Implement clock/reset generation with the exact timing from the spec.
3. Implement bus drivers (APB/AXI-Lite) and protocol monitors. Drivers wait
   for ready/valid; monitors sample on the correct edge.
4. Connect the DUT, drivers, monitors, reference model, and scoreboard.
5. Implement every directed scenario from `vplan.yaml` first. Mark each test
   with its `VS-xxx` ID.
6. Add constrained random stimulus: stalls, thresholds, mode/matrix,
   back-to-back transfers, and reset during activity. Record the seed.
7. Add a timeout to every test. A hung test is a failure, not a pass.
8. Provide `make smoke` and `make full` targets. Smoke must finish under two
   minutes; full runs the agreed seed count.
9. On failure, write seed, time, log, and waveform under `S6_tb/artifacts/`.
10. Run smoke and update the S6 manifest.

## Quality bar

- Tests fail for behavioral reasons, not because the TB drove X or Z.
- Random tests are reproducible from a recorded seed.
- The TB does not peek at internal RTL state unless the vplan explicitly
  requires it.
- A test that hangs is caught by a timeout.
- Waveforms are enabled on failure without slowing every passing run.

## Tool notes

- Set `TOPLEVEL`, `MODULE`, `SIM`, and `SEED` in the Makefile.
- Verilator needs `--timing` for cocotb; Icarus is the compatibility fallback.
- Keep the Python model import path stable so the TB and spec share it.
