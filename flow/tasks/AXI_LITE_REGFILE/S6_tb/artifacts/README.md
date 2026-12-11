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

## Phase 2 full tier

`make full` runs the directed suite plus the five random/stress scenarios
(VS-011/015/016/034/040) over seeds 1001..1120.  The last full run produced:

- 640 test executions (40 directed + 120 x 5 random), all PASS;
- 0 failures, 0 timeouts, 0 skipped, 0 waived;
- 72 elaborated SVA checks, 0 assertion failures;
- serial wall time 170.6 s (budget: about 25 min; no 4-worker pool was needed);
- functional coverage 153/154, cross coverage 102/102;
- Verilator DUT line coverage 96.43% (54/56), toggle 100.00% (1702/1702);
  the only uncovered lines are exhaustive-case `default` branches in
  `reg_block.sv` (reported in `sim/results/coverage_code_summary.txt`);
- VC-029 `sync_latency_2_samples` remains open as a proposed, unapproved
  unreachable-bin waiver in `coverage_waivers_proposed.md` (S6-OQ1).

`sim/results/` contains the full log, per-seed logs, per-VS logs, the aggregate
summary, `regression_counts.yaml`, merged functional/cross coverage and the
line/toggle report.  `sim/results/coverage/` contains the merged Verilator data
and the annotated source.  The per-VS logs are derived from the actual XML
results of the runs, not hand-written.

## Tool versions

- Verilator 5.055 devel (v5.054-573-g822dc1e5a)
- cocotb 2.1.0
- Python 3.12
