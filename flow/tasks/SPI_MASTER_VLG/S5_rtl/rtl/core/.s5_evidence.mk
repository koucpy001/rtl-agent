# Temporary S5 evidence builder for SPI_MASTER_VLG.
# This file is not an RTL deliverable; it is removed after the evidence run.
VERILATOR ?= /data/opencode/tools/oss-cad-suite/bin/verilator
YOSYS     ?= /data/opencode/tools/oss-cad-suite/bin/yosys
# The suite's bin/iverilog wrapper is self-referential in this install; the
# actual Icarus binary is libexec/iverilog in the same pinned suite.
IVERILOG  ?= /data/opencode/tools/oss-cad-suite/libexec/iverilog

SRC = spi_reset_sync.v spi_fifo.v spi_apb_regs.v spi_engine.v spi_master_top.v
EVIDENCE = ../../evidence

.PHONY: all lint synth icarus parity

all: lint synth icarus parity

lint:
	@mkdir -p $(EVIDENCE)
	@{ \
	  echo "# Verilator lint for SPI_MASTER_VLG"; \
	  echo "command: $(VERILATOR) --version"; \
	  $(VERILATOR) --version; \
	  echo; \
	  echo "command: $(VERILATOR) --lint-only -Wall -Wno-fatal --top-module spi_master_top $(SRC)"; \
	  $(VERILATOR) --lint-only -Wall -Wno-fatal --top-module spi_master_top $(SRC); \
	  echo "lint_exit: $$?"; \
	} > $(EVIDENCE)/lint.log 2>&1 || true

synth:
	@mkdir -p $(EVIDENCE)
	@{ \
	  echo "# Yosys synthesis for SPI_MASTER_VLG"; \
	  echo "command: $(YOSYS) -V"; \
	  $(YOSYS) -V; \
	  echo; \
	  echo "command: $(YOSYS) -p 'read_verilog $(SRC); synth -top spi_master_top; check; stat'"; \
	  $(YOSYS) -p 'read_verilog $(SRC); synth -top spi_master_top; check; stat'; \
	  echo "synth_exit: $$?"; \
	} > $(EVIDENCE)/synth.log 2>&1 || true

icarus:
	@mkdir -p $(EVIDENCE)
	@{ \
	  echo "# Icarus Verilog 2001 compile for SPI_MASTER_VLG"; \
	  echo "command: $(IVERILOG) -V"; \
	  timeout 120 $(IVERILOG) -V; \
	  echo; \
	  echo "command: timeout 120 $(IVERILOG) -g2001 -o /tmp/opencode/spi_master_top_vlg.out -s spi_master_top $(SRC)"; \
	  timeout 120 $(IVERILOG) -g2001 -o /tmp/opencode/spi_master_top_vlg.out -s spi_master_top $(SRC); \
	  echo "icarus_exit: $$?"; \
	} > $(EVIDENCE)/icarus.log 2>&1 || true

parity:
	@mkdir -p $(EVIDENCE)
	@{ \
	  echo "# Mechanical parameter/port parity: SPI_MASTER .sv -> SPI_MASTER_VLG .v"; \
	  echo "command: python3 s5_port_parity.py"; \
	  python3 s5_port_parity.py; \
	  echo "parity_exit: $$?"; \
	} > $(EVIDENCE)/port_parity.log 2>&1 || true
