TASK ?= SPI_MASTER
PYTHON ?= python3

.PHONY: test validate status report toolcheck package verify-package all

all: test validate

test:
	$(PYTHON) -m unittest discover -s tests -q

package:
	scripts/package_flow.sh dist

verify-package:
	scripts/verify_package.sh

validate:
	$(PYTHON) -m rtlctl validate $(TASK)

status:
	$(PYTHON) -m rtlctl status $(TASK)

report:
	$(PYTHON) -m rtlctl report $(TASK)

toolcheck:
	$(PYTHON) -m rtlctl toolcheck
