# SPI_MASTER cocotb + Verilator smoke harness (S6 Phase 1).
#
# Usage (from the repository root, with scripts/env.sh sourced):
#   make -C flow/tasks/SPI_MASTER/S6_tb/sim smoke
# or:
#   scripts/tb_make.sh SPI_MASTER smoke
#
# The smoke target runs every directed Phase 1 test once for each fixed seed in
# seeds_smoke.txt, writes one combined log, and preserves a failing seed's log
# plus a best-effort FST waveform under S6_tb/artifacts/.

SIM ?= verilator
TOPLEVEL := spi_master_top
MODULE := test_spi_smoke

# cocotb 2.x names; the lowercase aliases keep the documented MODULE/TOPLEVEL
# interface working without a deprecation warning when both are equal.
COCOTB_TOPLEVEL := $(TOPLEVEL)
COCOTB_TEST_MODULES := $(MODULE)

S6_DIR := $(abspath ..)
TB_DIR := $(abspath ../tb)
RTL_DIR := $(abspath ../../S5_rtl/rtl/core)

VERILOG_SOURCES := \
	$(RTL_DIR)/spi_master_top.sv \
	$(RTL_DIR)/spi_apb_regs.sv \
	$(RTL_DIR)/spi_fifo.sv \
	$(RTL_DIR)/spi_engine.sv \
	$(RTL_DIR)/spi_reset_sync.sv

EXTRA_ARGS := --timing -Wno-fatal

export PYTHONPATH := $(S6_DIR):$(TB_DIR):$(PYTHONPATH)

include $(shell cocotb-config --makefiles)/Makefile.sim

# Optional waveform dump: set WAVES=1.  VCD is used because the installed OSS
# CAD Suite FST writer needs lz4 headers that are not part of this toolchain.
# The generated Verilator executable writes dump.vcd; the smoke failure path
# copies it to artifacts/.
ifeq ($(WAVES),1)
COMPILE_ARGS += --trace --trace-structs
SIM_ARGS += --trace
endif

RESULTS_DIR := results
SMOKE_LOG := $(RESULTS_DIR)/smoke.log
SEEDS_FILE := seeds_smoke.txt
ARTIFACTS_DIR := ../artifacts

.PHONY: smoke full run clean-stale

smoke:
	@mkdir -p $(RESULTS_DIR)
	@set -o pipefail; \
	: > $(SMOKE_LOG); \
	for seed in $$(grep -vE '^[[:space:]]*(#|$$)' $(SEEDS_FILE)); do \
		echo "===== SMOKE SEED $$seed =====" | tee -a $(SMOKE_LOG); \
		if $(MAKE) --no-print-directory sim \
			COCOTB_RANDOM_SEED=$$seed \
			COCOTB_RESULTS_FILE=$(RESULTS_DIR)/seed$$seed.xml >>$(SMOKE_LOG) 2>&1; then \
			echo "PASS seed $$seed" | tee -a $(SMOKE_LOG); \
		else \
			echo "FAIL seed $$seed" | tee -a $(SMOKE_LOG); \
			mkdir -p $(ARTIFACTS_DIR); \
			stamp=$$(date -u +%Y%m%dT%H%M%SZ); \
			cp $(SMOKE_LOG) $(ARTIFACTS_DIR)/smoke_fail_seed$${seed}_$${stamp}.log; \
			if [ -f $(RESULTS_DIR)/seed$$seed.xml ]; then \
				cp $(RESULTS_DIR)/seed$$seed.xml $(ARTIFACTS_DIR)/smoke_fail_seed$${seed}_$${stamp}.xml; \
			fi; \
			echo "Rerunning failing seed $$seed with WAVES=1 for a waveform" | tee -a $(SMOKE_LOG); \
			$(MAKE) --no-print-directory sim \
				COCOTB_RANDOM_SEED=$$seed \
				COCOTB_RESULTS_FILE=$(RESULTS_DIR)/seed$${seed}_trace.xml \
				WAVES=1 SIM_BUILD=sim_build_trace >>$(SMOKE_LOG) 2>&1 || true; \
			for wave in dump.vcd dump.fst sim_build_trace/dump.vcd sim_build_trace/dump.fst; do \
				if [ -f $$wave ]; then \
					cp $$wave $(ARTIFACTS_DIR)/smoke_fail_seed$${seed}_$${stamp}.$${wave##*.}; \
					break; \
				fi; \
			done; \
			echo "Reproduce: make -C $(CURDIR) run SEED=$$seed" | tee -a $(SMOKE_LOG); \
			exit 1; \
		fi; \
	done; \
	echo "SMOKE: PASS (all seeds in $(SEEDS_FILE))" | tee -a $(SMOKE_LOG)

# Phase 1 does not yet implement the 67-scenario / 120-seed full regression.
# Keep the target explicit and honest instead of pretending smoke is full.
full:
	@echo "NOTE: S6 Phase 1 full target runs the smoke scenario set only." >&2
	@$(MAKE) smoke

run:
	$(MAKE) sim COCOTB_RANDOM_SEED=$(SEED) COCOTB_TEST_FILTER="$(TEST)"

# Remove trace-only artifacts from an earlier diagnostic run.  The intentional
# failure records under ../artifacts/ are never removed by this target.
clean-stale:
	@$(RM) -f $(RESULTS_DIR)/seed*_trace.xml dump.fst dump.vcd results.xml
	@$(RM) -rf sim_build_trace sim_build_trace2 sim_build_wave
