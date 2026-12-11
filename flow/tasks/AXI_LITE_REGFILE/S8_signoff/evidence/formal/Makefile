.PHONY: run verify
OSS_BIN := /data/opencode/tools/oss-cad-suite/bin
run:
	PATH=$(OSS_BIN):$$PATH python3 run_formal.py --all
verify:
	PATH=$(OSS_BIN):$$PATH python3 verify_formal_plan.py
