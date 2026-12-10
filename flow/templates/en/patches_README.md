# Patches: TASK_ID

This directory stores debug patches only; do not edit RTL/TB here.

## Rules

- One patch per failure, named `<FAIL-ID>-<short>.patch`.
- Each patch records: failure ID, root cause, affected files, regression
  command, and owner.
- The owning agent applies the patch; debug-engineer does not edit RTL/TB.
- After applying, rerun the failing seed and smoke, then update `failures.yaml`.
