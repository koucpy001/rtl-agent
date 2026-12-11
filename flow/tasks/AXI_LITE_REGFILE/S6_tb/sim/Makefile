# AXI_LITE_REGFILE cocotb + Verilator harness (S6 Phase 1).
#
# Usage (from the repository root, with scripts/env.sh sourced):
#   make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim smoke
#   make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim full
# or:
#   scripts/tb_make.sh AXI_LITE_REGFILE smoke
#
# smoke: the complete Phase 1 directed suite (VS-001..VS-045 minus the
#        random/stress scenarios) with a deterministic seed, one simulator run,
#        per-test timeouts, then per-VS logs and coverage reports.
# full:  Phase 2 placeholder.  It runs the same directed suite and states that
#        the 120-seed random regression is not implemented yet; it does not
#        pretend to close the full tier.
#
# WAVES=1 enables VCD dumping.  A failing smoke run re-runs the failing seed
# with waves and copies the seed, log, XML and waveform to ../artifacts/.

SIM ?= verilator
TOPLEVEL := axi_lite_regfile
MODULE := test_axi_lite_regfile

# cocotb 2.x names; the legacy aliases keep the documented TOPLEVEL/MODULE
# interface working without a deprecation warning when both are equal.
COCOTB_TOPLEVEL := $(TOPLEVEL)
COCOTB_TEST_MODULES := $(MODULE)

S6_DIR := $(abspath ..)
TB_DIR := $(abspath ../tb)
RTL_DIR := $(abspath ../../S5_rtl/rtl/core)
S1_DIR := $(abspath ../../S1_spec)

# Sources in the S3 coding_plan.md order (leaf modules first, top last), then
# the SVA checker bound to the top.
VERILOG_SOURCES := \
	$(RTL_DIR)/sync2_ff.sv \
	$(RTL_DIR)/reset_sync.sv \
	$(RTL_DIR)/axi_lite_slave.sv \
	$(RTL_DIR)/reg_block.sv \
	$(RTL_DIR)/axi_lite_regfile.sv \
	$(TB_DIR)/axi_lite_regfile_checker.sv

EXTRA_ARGS := --timing -Wno-fatal

export PYTHONPATH := $(S6_DIR):$(TB_DIR):$(S1_DIR):$(PYTHONPATH)
export S6_RESULTS_DIR := $(abspath $(CURDIR)/results)

include $(shell cocotb-config --makefiles)/Makefile.sim

# --assert is required for the bound SVA checker to run.
COMPILE_ARGS += --assert -Wno-DECLFILENAME

# Optional VCD waveform dump (the installed FST writer needs lz4 headers that
# are not part of this toolchain, so VCD is the supported format).
ifeq ($(WAVES),1)
COMPILE_ARGS += --trace --trace-structs
SIM_ARGS += --trace
endif

RESULTS_DIR ?= results
SMOKE_LOG := $(RESULTS_DIR)/smoke.log
SMOKE_XML := $(RESULTS_DIR)/smoke.xml
SMOKE_SEEDS := seeds_smoke.txt
FULL_SEEDS := seeds_full.txt
FULL_LOG := $(RESULTS_DIR)/full.log
ARTIFACTS_DIR := ../artifacts

.PHONY: smoke smoke-sim full run summarize clean-stale

smoke:
	@mkdir -p $(RESULTS_DIR)
	@set -o pipefail; \
	seed=$$(grep -vE '^[[:space:]]*(#|$$)' $(SMOKE_SEEDS) | head -1); \
	: > $(SMOKE_LOG); \
	echo "==================================================================" | tee -a $(SMOKE_LOG); \
	echo "AXI_LITE_REGFILE Phase 1 smoke: directed suite, seed $$seed" | tee -a $(SMOKE_LOG); \
	echo "Command: $(MAKE) -C $(CURDIR) smoke" | tee -a $(SMOKE_LOG); \
	echo "Verilator: $$(verilator --version 2>/dev/null | head -1)" | tee -a $(SMOKE_LOG); \
	echo "==================================================================" | tee -a $(SMOKE_LOG); \
	if $(MAKE) --no-print-directory smoke-sim COCOTB_RANDOM_SEED=$$seed >>$(SMOKE_LOG) 2>&1; then \
		echo "SMOKE SIM: PASS (seed $$seed)" | tee -a $(SMOKE_LOG); \
	else \
		rc=$$?; \
		echo "SMOKE SIM: FAIL (seed $$seed, rc=$$rc)" | tee -a $(SMOKE_LOG); \
		mkdir -p $(ARTIFACTS_DIR); \
		stamp=$$(date -u +%Y%m%dT%H%M%SZ); \
		cp $(SMOKE_LOG) $(ARTIFACTS_DIR)/smoke_fail_seed$${seed}_$${stamp}.log; \
		if [ -f $(SMOKE_XML) ]; then cp $(SMOKE_XML) $(ARTIFACTS_DIR)/smoke_fail_seed$${seed}_$${stamp}.xml; fi; \
		echo "Re-running failing seed $$seed with WAVES=1 for a waveform" | tee -a $(SMOKE_LOG); \
		$(MAKE) --no-print-directory smoke-sim \
			COCOTB_RANDOM_SEED=$$seed \
			COCOTB_RESULTS_FILE=$(RESULTS_DIR)/smoke_trace.xml \
			WAVES=1 SIM_BUILD=sim_build_trace >>$(SMOKE_LOG) 2>&1 || true; \
		for wave in dump.vcd dump.fst sim_build_trace/dump.vcd sim_build_trace/dump.fst; do \
			if [ -f $$wave ]; then \
				cp $$wave $(ARTIFACTS_DIR)/smoke_fail_seed$${seed}_$${stamp}.$${wave##*.}; \
				break; \
			fi; \
		done; \
		echo "Reproduce: make -C $(CURDIR) run SEED=$$seed" | tee -a $(SMOKE_LOG); \
		exit $$rc; \
	fi
	@python3 summarize.py --results $(SMOKE_XML) --log $(SMOKE_LOG) --dir $(RESULTS_DIR) | tee -a $(SMOKE_LOG)
	@echo "SMOKE: PASS (directed suite; per-VS logs in $(RESULTS_DIR))" | tee -a $(SMOKE_LOG)

smoke-sim:
	$(MAKE) --no-print-directory sim \
		COCOTB_RESULTS_FILE=$(SMOKE_XML) \
		COCOTB_RANDOM_SEED=$(COCOTB_RANDOM_SEED)
	@$(PYTHON_BIN) -m cocotb_tools.check_results $(SMOKE_XML)

# Phase 2 placeholder: the directed suite is the only implemented content.
# The 120-seed random scenarios (VS-011/015/016/034/040) and the formal target
# are intentionally not run here; see the S6 manifest open items.
full:
	@mkdir -p $(RESULTS_DIR)
	@: > $(FULL_LOG)
	@echo "FULL: Phase 2 placeholder - running the directed suite only" | tee -a $(FULL_LOG)
	@echo "FULL: random scenarios and seeds 1001..1120 are Phase 2" | tee -a $(FULL_LOG)
	@$(MAKE) --no-print-directory smoke >>$(FULL_LOG) 2>&1
	@echo "FULL: PLACEHOLDER DONE (directed subset only; 120-seed random + formal are Phase 2)" | tee -a $(FULL_LOG)

run:
	$(MAKE) --no-print-directory sim COCOTB_RANDOM_SEED=$(SEED) COCOTB_TEST_FILTER="$(TEST)"

summarize:
	@python3 summarize.py --results $(SMOKE_XML) --log $(SMOKE_LOG) --dir $(RESULTS_DIR)

clean-stale:
	@$(RM) -f $(RESULTS_DIR)/smoke_trace.xml dump.vcd dump.fst
	@$(RM) -rf sim_build_trace
