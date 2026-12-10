# Formal scratch targets (not a release artifact).
YOSYS ?= /data/opencode/tools/oss-cad-suite/bin/yosys
SBY   ?= /data/opencode/tools/oss-cad-suite/bin/sby

.PHONY: version run-logs probe-bind probe-hier probe-sva

version:
	@$(YOSYS) -V
	@$(SBY) --version

# Run every sby config in sorted order and capture its console log as
# <config>.log.  The console log is the durable per-property evidence; the
# FP-* work directories are scratch and are regenerated on every run.
run-logs:
	@rc=0; for f in $$(ls FP-*.sby | sort); do \
		echo "== $$f"; \
		if $(SBY) -f $$f > $${f%.sby}.log 2>&1; then \
			echo "$$f: pass"; \
		else \
			echo "$$f: fail"; rc=1; \
		fi; \
	done; exit $$rc

# Compare the matched SV and VLG simulation result sets (per-test statuses
# and the coverage summary).  Run the VLG full suite in ../sim/results and
# the SV full suite with RESULTS_DIR=results/dut_sv_full first.
compare:
	python3 compare_equivalence.py ../sim/results ../sim/results/dut_sv_full full
	python3 compare_equivalence.py ../sim/results ../sim/results/dut_sv smoke

probe-bind:
	@$(YOSYS) -q -p "read_verilog -formal -sv probe/leaf.sv probe/leaf_assert.sv probe/probe_bind_top.sv; hierarchy -top probe_bind_top; proc; check"

probe-hier:
	@$(YOSYS) -q -p "read_verilog -formal -sv probe/leaf.sv probe/probe_hier_top.sv; hierarchy -top probe_hier_top; proc; check"

probe-sva:
	@$(YOSYS) -q -p "read_verilog -formal -sv probe/sva_top.sv; hierarchy -top sva_top; proc; check"

probe-help:
	@$(YOSYS) -p "help bind; help rename; help connect; help add; help chformal" 2>&1 | head -120

probe-help2:
	@$(YOSYS) -p "help prep; help setattr; help dffinit; help formalff; help setundef" 2>&1 | head -160

probe-flat:
	@$(YOSYS) -q -p "read_verilog -formal -sv probe/leaf.sv probe/probe_hier_top.sv; cd probe_hier_top; flatten; rename -output u_leaf.state probe_state; write_verilog -noattr probe/flat_top.v" 
	@head -40 probe/flat_top.v

probe-flat2:
	@$(YOSYS) -q -p "read_verilog -formal -sv probe/leaf.sv probe/probe_hier_top.sv; cd probe_hier_top; flatten; proc; rename -output u_leaf.state probe_state; write_json probe/flat_dut.json; design -reset; read_json probe/flat_dut.json; read_verilog -formal -sv probe/probe_wrap.sv; hierarchy -top probe_wrap; proc; opt; check"
	@grep -n "probe_state" probe/flat_dut.v | head -20

probe-flat3:
	@$(YOSYS) -q -p "read_verilog -formal -sv probe/leaf.sv probe/probe_hier_top.sv; proc; cd probe_hier_top; flatten; rename -output u_leaf.state probe_state; write_json probe/flat_dut.json; design -reset; read_json probe/flat_dut.json; read_verilog -formal -sv probe/probe_wrap.sv; hierarchy -top probe_wrap; proc; opt; check"
	@grep -o "probe_state" probe/flat_dut.json | head -5

probe-sby:
	@$(SBY) -f probe/probe.sby

engine-probe:
	@$(SBY) -f fp_engine_probe.sby

fp-001:
	@$(SBY) -f FP-001.sby
	@$(SBY) -f FP-001-recovery.sby

fp-001-recovery:
	@$(SBY) -f FP-001-recovery.sby

fp-002:
	@$(SBY) -f FP-002_div0.sby
	@$(SBY) -f FP-002_div1.sby

fp-003:
	@$(SBY) -f FP-003_div0.sby
	@$(SBY) -f FP-003_div1.sby

fp-004:
	@$(SBY) -f FP-004.sby

fp-005:
	@$(SBY) -f FP-005.sby

fp-006:
	@$(SBY) -f FP-006.sby

fp-018:
	@$(SBY) -f FP-018.sby

fp-007:
	@$(SBY) -f FP-007.sby

fp-008:
	@$(SBY) -f FP-008.sby

fp-009:
	@$(SBY) -f FP-009.sby

fp-011:
	@$(SBY) -f FP-011.sby

fp-013:
	@$(SBY) -f FP-013.sby

fp-016:
	@$(SBY) -f FP-016.sby

fp-012:
	@$(SBY) -f FP-012_div0.sby
	@$(SBY) -f FP-012_div1.sby

fp-014:
	@$(SBY) -f FP-014.sby

fp-015:
	@$(SBY) -f FP-015.sby

fp-019:
	@$(SBY) -f FP-019_div0.sby
	@$(SBY) -f FP-019_div1.sby

fp-010:
	@$(SBY) -f FP-010.sby

fp-017:
	@$(SBY) -f FP-017.sby

names-engine:
	@$(YOSYS) -q -p "read_verilog ../../S5_rtl/rtl/core/spi_engine.v; hierarchy -top spi_engine; proc; cd spi_engine; write_verilog -noattr names_engine.v"
	@grep -E "wire|reg |input|output" names_engine.v | sed 's/^/ENG /'

names-apb:
	@$(YOSYS) -q -p "read_verilog ../../S5_rtl/rtl/core/spi_apb_regs.v; hierarchy -top spi_apb_regs; proc; cd spi_apb_regs; write_verilog -noattr names_apb.v"
	@grep -E "wire|reg |input|output" names_apb.v | sed 's/^/APB /'

names-fifo:
	@$(YOSYS) -q -p "read_verilog ../../S5_rtl/rtl/core/spi_fifo.v; hierarchy -top spi_fifo; proc; cd spi_fifo; write_verilog -noattr names_fifo.v"
	@grep -E "wire|reg |input|output" names_fifo.v | sed 's/^/FIFO /'

names-top:
	@$(YOSYS) -q -p "read_verilog ../../S5_rtl/rtl/core/spi_master_top.v ../../S5_rtl/rtl/core/spi_apb_regs.v ../../S5_rtl/rtl/core/spi_fifo.v ../../S5_rtl/rtl/core/spi_engine.v ../../S5_rtl/rtl/core/spi_reset_sync.v; hierarchy -top spi_master_top; proc; cd spi_master_top; flatten; write_verilog -noattr names_top.v"
	@grep -E "wire|reg |input|output" names_top.v | grep -E "u_engine|u_apb_regs|u_tx_fifo|u_rx_fifo|rst_sync_n|frame_complete|rx_push_ok|tx_push_ok|tx_done_set|rx_ovf_set|tx_ovf_set|int_status_q|int_en_q|tx_thresh_q|rx_thresh_q|state|level_q|push_ok|wr_ptr|rd_ptr" | sed 's/^/TOP /'

clean-scratch:
	@$(RM) -rf probe
	@$(RM) -f fp_engine_probe.sby fp_engine_probe_wrap.sv
	@$(RM) -f names_engine.v names_apb.v names_fifo.v names_top.v

collect-logs:
	@echo "tool: $$(/data/opencode/tools/oss-cad-suite/bin/yosys -V 2>/dev/null | head -1)" > formal_summary.log
	@echo "sby:  $$(/data/opencode/tools/oss-cad-suite/bin/sby --version 2>/dev/null | head -1)" >> formal_summary.log
	@echo "command: python3 -m rtlctl formal SPI_MASTER_VLG" >> formal_summary.log
	@for f in FP-*.log; do \
		case "$$f" in FP-002.log|FP-003.log|FP-012.log|FP-019.log) continue;; esac; \
		if [ -f "$$f" ]; then \
			if grep -q "DONE (PASS" "$$f"; then \
				echo "$${f%.log}.sby: pass" >> formal_summary.log; \
			else \
				echo "$${f%.log}.sby: fail" >> formal_summary.log; \
			fi; \
		fi; \
	done
	@if [ -f FP-002_div0.log ] && [ -f FP-002_div1.log ]; then \
		cat FP-002_div0.log FP-002_div1.log > FP-002.log; \
	fi
	@if [ -f FP-003_div0.log ] && [ -f FP-003_div1.log ]; then \
		cat FP-003_div0.log FP-003_div1.log > FP-003.log; \
	fi
	@if [ -f FP-012_div0.log ] && [ -f FP-012_div1.log ]; then \
		cat FP-012_div0.log FP-012_div1.log > FP-012.log; \
	fi
	@if [ -f FP-019_div0.log ] && [ -f FP-019_div1.log ]; then \
		cat FP-019_div0.log FP-019_div1.log > FP-019.log; \
	fi

clean-work:
	@for d in FP-* fp_engine_probe; do if [ -d "$$d" ]; then $(RM) -rf "$$d"; fi; done
