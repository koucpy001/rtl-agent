# SPI_MASTER cocotb + Verilator harness (S6 Phase 2a).
#
# Usage (from the repository root, with scripts/env.sh sourced):
#   make -C flow/tasks/SPI_MASTER/S6_tb/sim smoke
#   make -C flow/tasks/SPI_MASTER/S6_tb/sim full
# or:
#   scripts/tb_make.sh SPI_MASTER smoke
#   scripts/tb_make.sh SPI_MASTER full
#
# smoke: Phase 1 directed smoke tests over seeds_smoke.txt (1-10).
# full:  all Phase 2a directed scenarios once, then the random scenario set over
#        seeds_full.txt (1001-1120).  FULL_SEED_SUBSET can select a reduced set.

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
SMOKE_SEEDS := seeds_smoke.txt
FULL_SEEDS := seeds_full.txt
FULL_SEED_SUBSET ?=
FULL_DIRECTED_LOG := $(RESULTS_DIR)/full_directed.log
FULL_SEEDS_LOG := $(RESULTS_DIR)/full_seeds.log
FULL_LOG := $(RESULTS_DIR)/full.log
ARTIFACTS_DIR := ../artifacts

.PHONY: smoke full full-directed full-seeds run clean-stale

smoke:
	@mkdir -p $(RESULTS_DIR)
	@set -o pipefail; \
	: > $(SMOKE_LOG); \
	for seed in $$(grep -vE '^[[:space:]]*(#|$$)' $(SMOKE_SEEDS)); do \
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
	echo "SMOKE: PASS (all seeds in $(SMOKE_SEEDS))" | tee -a $(SMOKE_LOG)

# Full = all directed Phase 2a scenarios once, then the selected seeds of the
# random scenario set.  Set FULL_SEED_SUBSET="1001 1002" for a reduced run.
full: full-directed full-seeds
	@cat $(FULL_DIRECTED_LOG) $(FULL_SEEDS_LOG) > $(FULL_LOG)
	@echo "FULL: PASS (directed suite + seeds)" | tee -a $(FULL_LOG)

full-directed:
	@mkdir -p $(RESULTS_DIR)
	@set -o pipefail; \
	: > $(FULL_DIRECTED_LOG); \
	if $(MAKE) --no-print-directory sim \
		MODULE=test_spi_coverage,test_spi_full \
		COCOTB_RANDOM_SEED=1 \
		COCOTB_RESULTS_FILE=$(RESULTS_DIR)/full_directed.xml \
		>>$(FULL_DIRECTED_LOG) 2>&1; then \
		echo "FULL DIRECTED: PASS" | tee -a $(FULL_DIRECTED_LOG); \
	else \
		echo "FULL DIRECTED: FAIL" | tee -a $(FULL_DIRECTED_LOG); \
		mkdir -p $(ARTIFACTS_DIR); \
		stamp=$$(date -u +%Y%m%dT%H%M%SZ); \
		cp $(FULL_DIRECTED_LOG) $(ARTIFACTS_DIR)/full_directed_fail_$${stamp}.log; \
		exit 1; \
	fi

full-seeds:
	@mkdir -p $(RESULTS_DIR)
	@set -o pipefail; \
	: > $(FULL_SEEDS_LOG); \
	if [ -n "$(FULL_SEED_SUBSET)" ]; then seeds="$(FULL_SEED_SUBSET)"; \
	else seeds=$$(grep -vE '^[[:space:]]*(#|$$)' $(FULL_SEEDS)); fi; \
	for seed in $$seeds; do \
		echo "===== FULL SEED $$seed =====" | tee -a $(FULL_SEEDS_LOG); \
		if $(MAKE) --no-print-directory sim \
			MODULE=test_spi_full \
			COCOTB_RANDOM_SEED=$$seed \
			COCOTB_TEST_FILTER=test_random \
			COCOTB_RESULTS_FILE=$(RESULTS_DIR)/full_seed$$seed.xml \
			>>$(FULL_SEEDS_LOG) 2>&1; then \
			echo "PASS seed $$seed" | tee -a $(FULL_SEEDS_LOG); \
		else \
			echo "FAIL seed $$seed" | tee -a $(FULL_SEEDS_LOG); \
			mkdir -p $(ARTIFACTS_DIR); \
			stamp=$$(date -u +%Y%m%dT%H%M%SZ); \
			cp $(FULL_SEEDS_LOG) $(ARTIFACTS_DIR)/full_fail_seed$${seed}_$${stamp}.log; \
			if [ -f $(RESULTS_DIR)/full_seed$$seed.xml ]; then \
				cp $(RESULTS_DIR)/full_seed$$seed.xml $(ARTIFACTS_DIR)/full_fail_seed$${seed}_$${stamp}.xml; \
			fi; \
			exit 1; \
		fi; \
	done; \
	echo "FULL SEEDS: PASS ($$(echo $$seeds | wc -w) seed(s))" | tee -a $(FULL_SEEDS_LOG)

run:
	$(MAKE) sim COCOTB_RANDOM_SEED=$(SEED) COCOTB_TEST_FILTER="$(TEST)"

# Remove trace-only artifacts from an earlier diagnostic run.  The intentional
# failure records under ../artifacts/ are never removed by this target.
clean-stale:
	@$(RM) -f $(RESULTS_DIR)/seed*_trace.xml $(RESULTS_DIR)/full_probe*.xml \
		$(RESULTS_DIR)/full_seed*_probe.xml $(RESULTS_DIR)/full_directed_probe.xml \
		$(RESULTS_DIR)/cov_probe.xml dump.fst dump.vcd results.xml
	@$(RM) -rf sim_build_trace sim_build_trace2 sim_build_wave
