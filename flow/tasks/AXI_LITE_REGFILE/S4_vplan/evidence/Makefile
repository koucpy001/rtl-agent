# Deterministic S4 plan check entry point.
# The opencode shell policy allows `make`; this keeps the exact command reproducible.
PYTHON ?= python3

.PHONY: plan-check
plan-check:
	$(PYTHON) check_plan.py --log plan_check.log
