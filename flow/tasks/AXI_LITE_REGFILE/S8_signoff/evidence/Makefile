# S8-owned deterministic checks for AXI_LITE_REGFILE.
# Every target writes only under //flow/tasks/AXI_LITE_REGFILE/S8_signoff/.

EVID := $(CURDIR)
TASK := $(abspath $(EVID)/../..)
ROOT := $(abspath $(EVID)/../../../../..)
OSS_BIN := $(abspath $(ROOT)/../tools/oss-cad-suite/bin)
PYTHON ?= python3

RTL := $(TASK)/S5_rtl/rtl/core
RTL_FILES := $(RTL)/sync2_ff.sv $(RTL)/reset_sync.sv $(RTL)/axi_lite_slave.sv \
             $(RTL)/reg_block.sv $(RTL)/axi_lite_regfile.sv

.PHONY: hash-audit traceability structure model-selftest lut4 icarus prepare-formal formal-rerun formal-audit prepare-coverage coverage-rerun delivery manifest

hash-audit:
	$(PYTHON) $(EVID)/audit_hashes.py > $(EVID)/hash_audit.log 2>&1

traceability:
	$(PYTHON) $(EVID)/audit_traceability.py > $(EVID)/traceability_audit.log 2>&1

structure:
	$(PYTHON) $(EVID)/audit_structure.py > $(EVID)/structure_audit.log 2>&1

model-selftest:
	$(PYTHON) $(TASK)/S1_spec/model.py > $(EVID)/model_selftest.log 2>&1

# dffunmap -ce-only exposes flop enable muxes so abc -lut 4 is comparable to
# the S2 340-LUT4 estimate (the same flow S5 documented).
lut4:
	$(OSS_BIN)/yosys -p "read_verilog -sv $(RTL_FILES); synth -top axi_lite_regfile; dffunmap -ce-only; abc -lut 4; stat" > $(EVID)/synth_lut4.log 2>&1

icarus:
	$(OSS_BIN)/iverilog -g2012 -s axi_lite_regfile -o $(EVID)/icarus_smoke.out $(RTL_FILES) > $(EVID)/icarus.log 2>&1

prepare-formal:
	$(PYTHON) $(EVID)/prepare_formal_rerun.py > $(EVID)/formal_prepare.log 2>&1

formal-rerun:
	$(MAKE) -C $(EVID)/formal run > $(EVID)/formal_rerun.log 2>&1

formal-audit:
	$(PYTHON) $(EVID)/audit_formal.py > $(EVID)/formal_audit.log 2>&1

coverage-audit:
	$(PYTHON) $(EVID)/audit_coverage.py --functional $(EVID)/sim_full/coverage_functional.txt --cross $(EVID)/sim_full/coverage_cross.txt --code $(EVID)/sim_cov/coverage_code_summary.txt > $(EVID)/coverage_audit.log 2>&1

regression-audit:
	$(PYTHON) $(EVID)/audit_regression.py --dir $(EVID)/sim_full --smoke $(EVID)/sim_smoke --stdout $(EVID)/sim_full_stdout.log --task $(TASK) > $(EVID)/regression_audit.log 2>&1

prepare-coverage:
	$(PYTHON) $(EVID)/prepare_coverage_rerun.py > $(EVID)/coverage_prepare.log 2>&1

coverage-rerun:
	PATH=$(OSS_BIN):$$PATH $(MAKE) -C $(EVID)/coverage_sim coverage \
		RESULTS_DIR=$(EVID)/sim_cov \
		S6_RESULTS_DIR=$(EVID)/sim_cov \
		ARTIFACTS_DIR=$(EVID)/artifacts \
		RTL_DIR=$(TASK)/S5_rtl/rtl/core \
		TB_DIR=$(TASK)/S6_tb/tb \
		S1_DIR=$(TASK)/S1_spec \
		S6_DIR=$(TASK)/S6_tb > $(EVID)/coverage_rerun.log 2>&1

delivery:
	$(PYTHON) $(EVID)/build_delivery.py > $(EVID)/delivery_build.log 2>&1
	cd $(ROOT)/deliver/AXI_LITE_REGFILE && sha256sum -c SHA256SUMS > $(EVID)/delivery_check.log 2>&1

manifest:
	$(PYTHON) $(EVID)/build_manifest.py > $(EVID)/manifest_build.log 2>&1
