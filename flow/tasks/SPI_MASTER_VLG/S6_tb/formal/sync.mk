SRC := ../../../SPI_MASTER/S6_tb/formal
DST := .
YOSYS ?= /data/opencode/tools/oss-cad-suite/bin/yosys

FILES := formal_apb_env.sv formal_engine_env.sv formal_fifo_env.sv formal_top_env.sv \
         fp_001.sv fp_001_recovery.sv fp_002.sv fp_003.sv fp_004.sv fp_005.sv \
         fp_006.sv fp_007.sv fp_008.sv fp_009.sv fp_010.sv fp_011.sv fp_012.sv \
         fp_013.sv fp_014.sv fp_015.sv fp_016.sv fp_017.sv fp_018.sv fp_019.sv \
         gen_apb.ys gen_engine.ys gen_engine_recovery.ys gen_fifo.ys gen_top.ys \
         FP-001.sby FP-001-recovery.sby FP-002_div0.sby FP-002_div1.sby \
         FP-003_div0.sby FP-003_div1.sby FP-004.sby FP-005.sby FP-006.sby \
         FP-007.sby FP-008.sby FP-009.sby FP-010.sby FP-011.sby FP-012_div0.sby \
         FP-012_div1.sby FP-013.sby FP-014.sby FP-015.sby FP-016.sby FP-017.sby \
         FP-018.sby FP-019_div0.sby FP-019_div1.sby Makefile README.md

.PHONY: sync check self-destruct patch ffnames verify-copies
verify-copies:
	@rc=0; \
	for f in FP-*.sby; do \
		sed -E 's#(\.\./\.\./S5_rtl/rtl/core/spi_[a-z_]+)\.v#\1.sv#' $$f > /tmp/opencode/s6v_norm.sby; \
		cmp -s /tmp/opencode/s6v_norm.sby $(SRC)/$$f || { echo "sby differs beyond source list: $$f"; rc=1; }; \
	done; \
	for f in gen_apb.ys gen_engine.ys gen_engine_recovery.ys gen_fifo.ys gen_top.ys; do \
		sed -E 's#^read -formal (spi_)#read -formal -sv \1#; s#(spi_[a-z_]+)\.v#\1.sv#g' $$f > /tmp/opencode/s6v_norm.ys; \
		cmp -s /tmp/opencode/s6v_norm.ys $(SRC)/$$f || { echo "gen differs beyond read line: $$f"; rc=1; }; \
	done; \
	for f in formal_apb_env.sv formal_engine_env.sv formal_fifo_env.sv formal_top_env.sv \
	         fp_001.sv fp_001_recovery.sv fp_002.sv fp_003.sv fp_004.sv fp_005.sv \
	         fp_006.sv fp_007.sv fp_008.sv fp_009.sv fp_010.sv fp_011.sv fp_012.sv \
	         fp_013.sv fp_014.sv fp_015.sv fp_016.sv fp_017.sv fp_018.sv fp_019.sv; do \
		cmp -s $$f $(SRC)/$$f || { echo "wrapper differs: $$f"; rc=1; }; \
	done; \
	if [ $$rc -eq 0 ]; then echo "verify-copies: PASS (24 sby, 5 gen, 24 wrappers)"; fi; exit $$rc
ffnames:
	$(YOSYS) -s scratch_ff.ys

compare:
	python3 compare_equivalence.py ../sim/results ../sim/results/dut_sv_full full
	python3 compare_equivalence.py ../sim/results ../sim/results/dut_sv smoke
sync:
	cp $(addprefix $(SRC)/,$(FILES)) $(DST)/
	@echo "copied $(words $(FILES)) files"

patch:
	sed -i -E 's#(\.\./\.\./S5_rtl/rtl/core/spi_[a-z_]+)\.sv#\1.v#' FP-*.sby
	sed -i -E '/^read -formal -sv spi_/ s/read -formal -sv /read -formal /; /^read -formal spi_/ s/\.sv/\.v/g' gen_*.ys
	sed -i -E '/read_verilog .*S5_rtl/ s#read_verilog -sv #read_verilog #; /read_verilog .*S5_rtl/ s#(S5_rtl/rtl/core/spi_[a-z_]+)\.sv#\1.v#g' Makefile
	@echo "patched DUT sources to Verilog-2001 .v"

check:
	@sha256sum $(FILES)

self-destruct:
	$(RM) scratch_ff.ys
