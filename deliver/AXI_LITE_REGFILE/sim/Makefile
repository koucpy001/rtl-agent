# AXI_LITE_REGFILE cocotb + Verilator harness (S6 Phase 2).
#
# Usage (from the repository root, with scripts/env.sh sourced):
#   make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim smoke
#   make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim full
#   make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim coverage
# or:
#   scripts/tb_make.sh AXI_LITE_REGFILE smoke
#
# smoke:    the 40 directed scenarios, deterministic seed 1, one simulator run.
# full:     directed suite + seeds 1001..1120 running the five random/stress
#           scenarios (VS-011/015/016/034/040); per-seed logs and aggregate
#           counts; failures preserve seed/log/XML/VCD in ../artifacts/.
# coverage: the full tier under Verilator line/toggle instrumentation, merged
#           with verilator_coverage; reports against the S4 targets.
#
# WAVES=1 enables VCD dumping.  A failing run re-runs the failing seed with
# waves and copies the seed, log, XML and waveform to ../artifacts/.

SIM ?= verilator
TOPLEVEL := axi_lite_regfile
DIRECTED_MODULE := test_axi_lite_regfile
RANDOM_MODULE := test_axi_lite_random
MODULE ?= $(DIRECTED_MODULE)
RANDOM_FILTER := test_vs_011|test_vs_015|test_vs_016|test_vs_034|test_vs_040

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

# Coverage hooks (overridden by the coverage target).
COVERAGE_ARGS ?=
COVERAGE_SIM_ARGS ?=
COMPILE_ARGS += $(COVERAGE_ARGS)
SIM_ARGS += $(COVERAGE_SIM_ARGS)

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
FULL_DIRECTED_LOG := $(RESULTS_DIR)/full_directed.log
FULL_DIRECTED_XML := $(RESULTS_DIR)/full_directed.xml
FULL_SEEDS_LOG := $(RESULTS_DIR)/full_seeds.log
COV_DIR ?= $(RESULTS_DIR)/coverage
COVJSON_DIR := $(RESULTS_DIR)/covjson
COV_ARGS := --coverage-line --coverage-toggle
VERILATOR_COVERAGE ?= verilator_coverage
FULL_SEED_SUBSET ?=
ARTIFACTS_DIR := ../artifacts

.PHONY: smoke smoke-sim full full-directed full-seeds full-summary coverage coverage-directed coverage-seeds coverage-report run summarize clean-stale

# ----------------------------------------------------------------------
# Smoke: directed suite only
# ----------------------------------------------------------------------
smoke:
	@mkdir -p $(RESULTS_DIR)
	@set -o pipefail; \
	seed=$$(grep -vE '^[[:space:]]*(#|$$)' $(SMOKE_SEEDS) | head -1); \
	: > $(SMOKE_LOG); \
	echo "==================================================================" | tee -a $(SMOKE_LOG); \
	echo "AXI_LITE_REGFILE smoke: directed suite, seed $$seed" | tee -a $(SMOKE_LOG); \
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
		echo "Reproduce: make -C $(CURDIR) run SEED=$$seed MODULE=$(DIRECTED_MODULE)" | tee -a $(SMOKE_LOG); \
		exit $$rc; \
	fi
	@python3 summarize.py --results $(SMOKE_XML) --log $(SMOKE_LOG) --dir $(RESULTS_DIR) | tee -a $(SMOKE_LOG)
	@echo "SMOKE: PASS (directed suite; per-VS logs in $(RESULTS_DIR))" | tee -a $(SMOKE_LOG)

smoke-sim:
	$(MAKE) --no-print-directory sim \
		COCOTB_RESULTS_FILE=$(SMOKE_XML) \
		COCOTB_RANDOM_SEED=$(COCOTB_RANDOM_SEED)
	@$(PYTHON_BIN) -m cocotb_tools.check_results $(SMOKE_XML)

# ----------------------------------------------------------------------
# Full: directed + seeds 1001..1120 of the random/stress module
# ----------------------------------------------------------------------
full: full-directed full-seeds full-summary
	@echo "FULL: PASS (directed suite + 120 random seeds; see $(FULL_LOG))"

full-directed:
	@mkdir -p $(RESULTS_DIR)
	@$(RM) -rf $(COVJSON_DIR)
	@mkdir -p $(COVJSON_DIR)
	@echo "===== FULL DIRECTED (seed 1) =====" > $(FULL_DIRECTED_LOG)
	@if S6_COVERAGE_JSON=$(abspath $(COVJSON_DIR)/directed.json) $(MAKE) --no-print-directory sim \
			MODULE=$(DIRECTED_MODULE) \
			COCOTB_RANDOM_SEED=1 \
			COCOTB_RESULTS_FILE=$(FULL_DIRECTED_XML) >>$(FULL_DIRECTED_LOG) 2>&1 \
		&& $(PYTHON_BIN) -m cocotb_tools.check_results $(FULL_DIRECTED_XML) >>$(FULL_DIRECTED_LOG) 2>&1; then \
		echo "FULL DIRECTED: PASS" | tee -a $(FULL_DIRECTED_LOG); \
	else \
		rc=$$?; \
		echo "FULL DIRECTED: FAIL (rc=$$rc)" | tee -a $(FULL_DIRECTED_LOG); \
		mkdir -p $(ARTIFACTS_DIR); \
		stamp=$$(date -u +%Y%m%dT%H%M%SZ); \
		cp $(FULL_DIRECTED_LOG) $(ARTIFACTS_DIR)/full_directed_fail_$${stamp}.log; \
		if [ -f $(FULL_DIRECTED_XML) ]; then cp $(FULL_DIRECTED_XML) $(ARTIFACTS_DIR)/full_directed_fail_$${stamp}.xml; fi; \
		exit $$rc; \
	fi

full-seeds:
	@mkdir -p $(RESULTS_DIR)
	@set -o pipefail; \
	: > $(FULL_SEEDS_LOG); \
	seeds="$$(grep -vE '^[[:space:]]*(#|$$)' $(FULL_SEEDS))"; \
	if [ -n "$(FULL_SEED_SUBSET)" ]; then seeds="$(FULL_SEED_SUBSET)"; fi; \
	count=0; \
	for seed in $$seeds; do \
		echo "===== FULL SEED $$seed =====" | tee -a $(FULL_SEEDS_LOG); \
		if S6_COVERAGE_JSON=$(abspath $(COVJSON_DIR)/seed$$seed.json) $(MAKE) --no-print-directory sim \
				MODULE=$(RANDOM_MODULE) \
				COCOTB_RANDOM_SEED=$$seed \
				COCOTB_RESULTS_FILE=$(RESULTS_DIR)/seed$$seed.xml \
				>$(RESULTS_DIR)/seed$$seed.log 2>&1 \
			&& $(PYTHON_BIN) -m cocotb_tools.check_results $(RESULTS_DIR)/seed$$seed.xml >>$(RESULTS_DIR)/seed$$seed.log 2>&1; then \
			echo "PASS seed $$seed" | tee -a $(FULL_SEEDS_LOG); \
		else \
			rc=$$?; \
			echo "FAIL seed $$seed (rc=$$rc)" | tee -a $(FULL_SEEDS_LOG); \
			mkdir -p $(ARTIFACTS_DIR); \
			stamp=$$(date -u +%Y%m%dT%H%M%SZ); \
			cp $(FULL_SEEDS_LOG) $(ARTIFACTS_DIR)/full_fail_seed$${seed}_$${stamp}.log; \
			cp $(RESULTS_DIR)/seed$$seed.log $(ARTIFACTS_DIR)/full_fail_seed$${seed}_$${stamp}_sim.log; \
			if [ -f $(RESULTS_DIR)/seed$$seed.xml ]; then cp $(RESULTS_DIR)/seed$$seed.xml $(ARTIFACTS_DIR)/full_fail_seed$${seed}_$${stamp}.xml; fi; \
			echo "Re-running failing seed $$seed with WAVES=1 for a waveform" | tee -a $(FULL_SEEDS_LOG); \
			$(MAKE) --no-print-directory sim \
				MODULE=$(RANDOM_MODULE) \
				COCOTB_RANDOM_SEED=$$seed \
				COCOTB_RESULTS_FILE=$(RESULTS_DIR)/seed$${seed}_trace.xml \
				WAVES=1 SIM_BUILD=sim_build_trace >>$(RESULTS_DIR)/seed$${seed}.log 2>&1 || true; \
			for wave in dump.vcd dump.fst sim_build_trace/dump.vcd sim_build_trace/dump.fst; do \
				if [ -f $$wave ]; then \
					cp $$wave $(ARTIFACTS_DIR)/full_fail_seed$${seed}_$${stamp}.$${wave##*.}; \
					break; \
				fi; \
			done; \
			echo "Reproduce: make -C $(CURDIR) run SEED=$$seed MODULE=$(RANDOM_MODULE) TEST='$(RANDOM_FILTER)'" | tee -a $(FULL_SEEDS_LOG); \
			exit $$rc; \
		fi; \
		count=$$((count + 1)); \
	done; \
	echo "FULL SEEDS: PASS ($$count seeds)" | tee -a $(FULL_SEEDS_LOG)

full-summary:
	@python3 merge_coverage.py --dir $(COVJSON_DIR) --out $(RESULTS_DIR)
	@cat $(FULL_DIRECTED_LOG) $(RESULTS_DIR)/seed*.log $(FULL_SEEDS_LOG) > $(FULL_LOG)
	@python3 summarize_full.py --dir $(RESULTS_DIR) --directed $(FULL_DIRECTED_XML) --seeds $(FULL_SEEDS) --log $(FULL_LOG) | tee -a $(FULL_LOG)

# ----------------------------------------------------------------------
# Coverage: full tier under Verilator line/toggle instrumentation
# ----------------------------------------------------------------------
coverage:
	@$(RM) -rf $(COV_DIR)
	@mkdir -p $(COV_DIR)
	@$(MAKE) --no-print-directory coverage-directed
	@$(MAKE) --no-print-directory coverage-seeds
	@$(MAKE) --no-print-directory coverage-report
	@echo "COVERAGE: DONE (see $(RESULTS_DIR)/coverage_line_toggle.txt)"

coverage-directed:
	@$(MAKE) --no-print-directory sim \
		MODULE=$(DIRECTED_MODULE) \
		COCOTB_RANDOM_SEED=1 \
		SIM_BUILD=sim_build_cov \
		COVERAGE_ARGS="$(COV_ARGS)" \
		COVERAGE_SIM_ARGS="+verilator+coverage+file+$(abspath $(COV_DIR)/directed.dat)" \
		COCOTB_RESULTS_FILE=$(abspath $(COV_DIR)/directed.xml) \
		>$(COV_DIR)/directed.log 2>&1
	@$(PYTHON_BIN) -m cocotb_tools.check_results $(COV_DIR)/directed.xml

coverage-seeds:
	@set -o pipefail; \
	: > $(COV_DIR)/seeds.log; \
	for seed in $$(grep -vE '^[[:space:]]*(#|$$)' $(FULL_SEEDS)); do \
		if $(MAKE) --no-print-directory sim \
				MODULE=$(RANDOM_MODULE) \
				COCOTB_RANDOM_SEED=$$seed \
				SIM_BUILD=sim_build_cov \
				COVERAGE_ARGS="$(COV_ARGS)" \
				COVERAGE_SIM_ARGS="+verilator+coverage+file+$(abspath $(COV_DIR)/seed$$seed.dat)" \
				COCOTB_RESULTS_FILE=$(abspath $(COV_DIR)/seed$$seed.xml) \
				>$(COV_DIR)/seed$$seed.log 2>&1 \
			&& $(PYTHON_BIN) -m cocotb_tools.check_results $(COV_DIR)/seed$$seed.xml >>$(COV_DIR)/seed$$seed.log 2>&1; then \
			echo "PASS coverage seed $$seed" | tee -a $(COV_DIR)/seeds.log; \
		else \
			echo "FAIL coverage seed $$seed" | tee -a $(COV_DIR)/seeds.log; \
			exit 1; \
		fi; \
	done; \
	echo "COVERAGE SEEDS: PASS (120 seeds)" | tee -a $(COV_DIR)/seeds.log

coverage-report:
	@$(VERILATOR_COVERAGE) --write $(COV_DIR)/coverage.dat $(COV_DIR)/*.dat
	@$(VERILATOR_COVERAGE) --report summary,hier $(COV_DIR)/coverage.dat > $(RESULTS_DIR)/coverage_line_toggle.txt
	@$(VERILATOR_COVERAGE) --annotate $(COV_DIR)/annotated $(COV_DIR)/coverage.dat > $(COV_DIR)/annotate.log
	@python3 coverage_report.py \
		--report $(RESULTS_DIR)/coverage_line_toggle.txt \
		--annotated $(COV_DIR)/annotated \
		--out $(RESULTS_DIR)/coverage_code_summary.txt

# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
run:
	$(MAKE) --no-print-directory sim MODULE=$(MODULE) COCOTB_RANDOM_SEED=$(SEED) COCOTB_TEST_FILTER="$(TEST)"

summarize:
	@python3 summarize.py --results $(SMOKE_XML) --log $(SMOKE_LOG) --dir $(RESULTS_DIR)

clean-stale:
	@$(RM) -f $(RESULTS_DIR)/smoke_trace.xml dump.vcd dump.fst
	@$(RM) -rf sim_build_trace sim_build_cov $(COV_DIR)
