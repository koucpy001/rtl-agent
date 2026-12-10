# SPI_MASTER_VLG cocotb + Verilator harness.
#
# Usage (from the repository root, with scripts/env.sh sourced):
#   make -C flow/tasks/SPI_MASTER_VLG/S6_tb/sim smoke
#   make -C flow/tasks/SPI_MASTER_VLG/S6_tb/sim full
# or:
#   scripts/tb_make.sh SPI_MASTER_VLG smoke DUT=vlg
#   scripts/tb_make.sh SPI_MASTER_VLG full DUT=vlg
#
# smoke: Phase 1 directed smoke tests over seeds_smoke.txt (1-10).
# full:  all Phase 2a directed scenarios once, then the random scenario set over
#        seeds_full.txt (1001-1120).  FULL_SEED_SUBSET can select a reduced set.
#
# DUT build profile (Q-VLG-1): DUT=vlg selects the Verilog-2001 port in this
# task; DUT=sv selects the signed-off SystemVerilog DUT in SPI_MASTER.  The
# profile changes only the RTL source list.  Test modules, seeds, scoreboard,
# assertions, and coverage bins are identical.

SIM ?= verilator
TOPLEVEL := spi_master_top
MODULE := test_spi_smoke

# cocotb 2.x names; the lowercase aliases keep the documented MODULE/TOPLEVEL
# interface working without a deprecation warning when both are equal.
COCOTB_TOPLEVEL := $(TOPLEVEL)
COCOTB_TEST_MODULES := $(MODULE)

S6_DIR := $(abspath ..)
TB_DIR := $(abspath ../tb)

DUT ?= vlg
ifeq ($(DUT),vlg)
RTL_DIR ?= $(abspath ../../S5_rtl/rtl/core)
RTL_EXT := v
else ifeq ($(DUT),sv)
RTL_DIR ?= $(abspath ../../../SPI_MASTER/S5_rtl/rtl/core)
RTL_EXT := sv
else
$(error DUT=$(DUT) is invalid; use DUT=vlg or DUT=sv)
endif

# Exported so the structural VS-023/VS-044 analysis test checks the selected
# DUT's sources instead of a hardcoded file set.
export RTL_DIR
export RTL_EXT

# One build directory per DUT profile: switching DUT must never reuse a binary
# compiled from the other source list.
SIM_BUILD ?= sim_build_$(DUT)

VERILOG_SOURCES := \
	$(RTL_DIR)/spi_master_top.$(RTL_EXT) \
	$(RTL_DIR)/spi_apb_regs.$(RTL_EXT) \
	$(RTL_DIR)/spi_fifo.$(RTL_EXT) \
	$(RTL_DIR)/spi_engine.$(RTL_EXT) \
	$(RTL_DIR)/spi_reset_sync.$(RTL_EXT)

EXTRA_ARGS := --timing -Wno-fatal

export PYTHONPATH := $(S6_DIR):$(TB_DIR):$(PYTHONPATH)

include $(shell cocotb-config --makefiles)/Makefile.sim

# Coverage-specific additions.  These are empty for the existing smoke/full
# targets, so their compile/run command lines are unchanged.  The coverage
# target overrides them on the sub-make command line.
COVERAGE_ARGS ?=
COVERAGE_SIM_ARGS ?=
COMPILE_ARGS += $(COVERAGE_ARGS)
SIM_ARGS += $(COVERAGE_SIM_ARGS)

# Optional waveform dump: set WAVES=1.  VCD is used because the installed OSS
# CAD Suite FST writer needs lz4 headers that are not part of this toolchain.
# The generated Verilator executable writes dump.vcd; the smoke failure path
# copies it to artifacts/.
ifeq ($(WAVES),1)
COMPILE_ARGS += --trace --trace-structs
SIM_ARGS += --trace
endif

RESULTS_DIR ?= results
SMOKE_LOG := $(RESULTS_DIR)/smoke.log
SMOKE_SEEDS := seeds_smoke.txt
FULL_SEEDS := seeds_full.txt
FULL_SEED_SUBSET ?=
FULL_DIRECTED_LOG := $(RESULTS_DIR)/full_directed.log
FULL_SEEDS_LOG := $(RESULTS_DIR)/full_seeds.log
FULL_LOG := $(RESULTS_DIR)/full.log
ARTIFACTS_DIR := ../artifacts
# All coverage artifacts derive from RESULTS_DIR.  Pass
# RESULTS_DIR=S8_signoff/evidence/<dir> for a later re-run so the hashed S6
# results/ artifacts are not touched.
COV_DIR := $(RESULTS_DIR)/coverage
COV_DATA := $(abspath $(COV_DIR)/coverage.dat)
COV_MERGED := $(COV_DIR)/coverage_merged.dat
COV_LOG := $(COV_DIR)/coverage.log
COV_XML := $(COV_DIR)/coverage.xml
COV_REPORT := $(RESULTS_DIR)/coverage_line_toggle.txt
VERILATOR_COVERAGE ?= verilator_coverage

.PHONY: smoke full full-directed full-seeds run clean-stale coverage coverage-report coverage-annotate summaries clean-coverage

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
				WAVES=1 SIM_BUILD=sim_build_trace_$(DUT) >>$(SMOKE_LOG) 2>&1 || true; \
			for wave in dump.vcd dump.fst sim_build_trace_$(DUT)/dump.vcd sim_build_trace_$(DUT)/dump.fst; do \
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

# Line/toggle coverage run.  Uses a separate SIM_BUILD and results/coverage
# directory so the raw smoke/full logs and results.xml are not overwritten.
# Compile-time flags are appended via COMPILE_ARGS; the runtime coverage-file
# plusarg is delivered via SIM_ARGS.  The report is generated from the merged
# Verilator coverage database; no numbers are hand-entered.
coverage:
	@mkdir -p $(COV_DIR)
	@set -o pipefail; \
	: > $(COV_LOG); \
	if $(MAKE) --no-print-directory sim \
		MODULE=test_spi_coverage,test_spi_full \
		COCOTB_RANDOM_SEED=1 \
		COCOTB_RESULTS_FILE=$(COV_XML) \
		SIM_BUILD=sim_build_cov_$(DUT) \
		COVERAGE_ARGS="--coverage-line --coverage-toggle" \
		COVERAGE_SIM_ARGS="+verilator+coverage+file+$(COV_DATA)" \
		>>$(COV_LOG) 2>&1; then \
		echo "COVERAGE SIM: PASS" | tee -a $(COV_LOG); \
	else \
		echo "COVERAGE SIM: FAIL" | tee -a $(COV_LOG); \
		exit 1; \
	fi
	@if [ ! -f $(COV_DATA) ] && [ -f coverage.dat ]; then \
		cp coverage.dat $(COV_DATA); \
	fi
	@test -f $(COV_DATA) || (echo "ERROR: $(COV_DATA) missing" >&2 && exit 1)
	@$(VERILATOR_COVERAGE) --write $(COV_MERGED) $(COV_DATA)
	@$(MAKE) --no-print-directory coverage-report
	@echo "COVERAGE: PASS ($(COV_REPORT))" | tee -a $(COV_LOG)

coverage-report:
	@test -f $(COV_MERGED) || (echo "ERROR: $(COV_MERGED) missing" >&2 && exit 1)
	@{ \
		echo "# SPI_MASTER line/toggle coverage"; \
		echo "# Command: make -C $(CURDIR) coverage"; \
		echo "# Verilator: $$(verilator --version 2>/dev/null | head -1)"; \
		echo "# Raw data: $(COV_DATA)"; \
		echo "# Merge: $(VERILATOR_COVERAGE) --write $(COV_MERGED) $(COV_DATA)"; \
		echo "# Report: $(VERILATOR_COVERAGE) --report summary,hier $(COV_MERGED)"; \
		echo "# Targets: line >= 95%, toggle >= 85%"; \
		echo "# Per-file table: the Design Unit Coverage Summary below is per RTL file"; \
		echo "# (spi_apb_regs.sv, spi_engine.sv, spi_fifo.sv, spi_master_top.sv, spi_reset_sync.sv)."; \
		echo "# The hierarchy report is collapsed by the tool and is not per-instance."; \
		echo "#"; \
		$(VERILATOR_COVERAGE) --report summary,hier $(COV_MERGED); \
	} > $(COV_REPORT)
	@echo "COVERAGE REPORT: $(COV_REPORT)"

coverage-annotate:
	@test -f $(COV_MERGED) || (echo "ERROR: $(COV_MERGED) missing" >&2 && exit 1)
	@$(VERILATOR_COVERAGE) --annotate $(COV_DIR)/annotated $(COV_MERGED)
	@echo "COVERAGE ANNOTATE: $(COV_DIR)/annotated"

# Generate the named S6 evidence summaries from the existing raw logs.  This
# does not rerun any simulation.  Provenance is recorded explicitly so the
# evidence states whether smoke/full were rerun in this addendum.
SUMMARIZE_ARGS ?=
summaries:
	@python3 summarize.py $(SUMMARIZE_ARGS)

# Remove only the coverage build directories; the coverage evidence under
# results/coverage/ and the line/toggle report are retained.
clean-coverage:
	@$(RM) -rf sim_build_cov sim_build_cov_vlg sim_build_cov_sv

run:
	$(MAKE) sim COCOTB_RANDOM_SEED=$(SEED) COCOTB_TEST_FILTER="$(TEST)"

# Remove trace-only artifacts from an earlier diagnostic run.  The intentional
# failure records under ../artifacts/ are never removed by this target.
clean-stale:
	@$(RM) -f $(RESULTS_DIR)/seed*_trace.xml $(RESULTS_DIR)/full_probe*.xml \
		$(RESULTS_DIR)/full_seed*_probe.xml $(RESULTS_DIR)/full_directed_probe.xml \
		$(RESULTS_DIR)/cov_probe.xml dump.fst dump.vcd results.xml
	@$(RM) -rf sim_build_trace sim_build_trace2 sim_build_wave \
		sim_build_trace_$(DUT)
