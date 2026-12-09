---
name: RTL Signoff Report
description: Build an evidence index, audit gate history, report regression/static/coverage/formal results, and prepare the delivery view. Use in S8 before ACCEPT.
---

# RTL Signoff Report

## When to use

S8 starts, or a delivery/review asks for the evidence package.

## Procedure

1. Verify gate history in `gates.yaml`: G1, G2, G3, ACCEPT. Check approver and
   timestamp; a missing or self-approved gate is a hard failure.
2. Run the deterministic checks yourself through `rtlctl`: lint, synthesis,
   smoke regression. Compare with the reported results.
3. Build the evidence index:
   - every must-pass `VF-xxx` -> scenario/seed, assertion, formal proof, or
     analysis;
   - command, tool version, and output path;
   - pass/fail and any waiver.
4. Report regression as counts, not only a percentage: total, pass, fail,
   timeout, skip, waived.
5. Report coverage with holes and waivers. A waiver needs a rationale and a
   human owner.
6. Report static checks: lint errors, synthesis latches/multi-driver/undriven,
   CDC/RDC results if applicable.
7. Report formal: property, depth, result, assumptions, and any downgraded
   property.
8. Write `signoff.md`, `evidence.md`, and `tool_report.md`.
9. Copy RTL, TB, register map, and integration notes into `deliver/<task>/`.
   Do not edit sources during the copy.
10. Ask the human to approve ACCEPT. Do not run `rtlctl gate`.

## Quality bar

- Every claim has a path or a command behind it.
- Known exclusions and residual risks are explicit.
- The delivery view is self-contained and matches the approved manifests.
- Red checks are reported as red.
- The report states what would invalidate the signoff.

## Template sections

Scope delivered; gate history; verification evidence; regression; static
checks; coverage; formal; integration notes; residual risks; waivers.
