# S6 failure artifacts and reproduction

This directory holds the minimal failure evidence required by the S6 and S7
workflow.  A passing smoke run leaves it empty.

## What `make smoke` does on failure

`sim/Makefile` runs the directed suite with the first seed from
`sim/seeds_smoke.txt` (seed 1 in Phase 1).  When the simulation exits non-zero:

1. the complete simulation log is copied to
   `artifacts/smoke_fail_seed<SEED>_<UTCSTAMP>.log`;
2. the cocotb JUnit result is copied to
   `artifacts/smoke_fail_seed<SEED>_<UTCSTAMP>.xml`;
3. the failing seed is re-run with `WAVES=1` in a separate build directory and
   the resulting `dump.vcd` is copied to
   `artifacts/smoke_fail_seed<SEED>_<UTCSTAMP>.vcd`;
4. the log records the exact reproduction command.

The seed, test name, simulation time, expected value and observed cycle are in
the log.  The scoreboard raises on the first mismatch, so the failing cycle is
the cycle reported in the assertion message.

## Reproduce

From the repository root, with `scripts/env.sh` sourced:

```bash
make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim smoke
make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim run SEED=1 TEST=test_vs_045_next_request_t3
make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim run SEED=1 TEST=test_vs_045_next_request_t3 WAVES=1
```

`make run` runs one test with a recorded seed.  `WAVES=1` adds
`--trace --trace-structs` and writes `dump.vcd` in the simulation directory.
The Verilator VCD writer is used because the installed FST writer requires lz4
headers that are not part of this toolchain.

If the agent sandbox does not allow a direct `make` invocation, use the
project wrapper (it sets the venv and OSS CAD Suite PATH):

```bash
python3 flow/tasks/AXI_LITE_REGFILE/S6_tb/run_harness.py smoke
python3 flow/tasks/AXI_LITE_REGFILE/S6_tb/run_harness.py sim \
  COCOTB_TEST_FILTER=test_vs_045 COCOTB_RANDOM_SEED=1
```

## Phase 1 result

The Phase 1 directed smoke suite passes with seed 1:

- 40 tests (all non-random VS IDs: VS-001..VS-010, VS-012..VS-014,
  VS-017..VS-033, VS-035..VS-039, VS-041..VS-045);
- 72 elaborated SVA checks enabled in `tb/axi_lite_regfile_checker.sv`;
- 0 assertion failures, 0 scoreboard mismatches, 0 timeouts;
- clean-build wall time about 16 s (budget: under 2 minutes);
- functional coverage 150/154, cross coverage 102/102 from the directed suite.

`sim/results/` contains the aggregate smoke log, the per-VS logs, the assertion
summary, the coverage reports and `regression_counts.yaml`.  The per-VS logs are
derived from the actual `results.xml` of the run, not hand-written.

## Tool versions

- Verilator 5.055 devel (v5.054-573-g822dc1e5a)
- cocotb 2.1.0
- Python 3.12
