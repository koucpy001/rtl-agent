---
name: RTL Task Intake
description: Classify a new RTL task, capture scope and constraints, and produce the S0 task brief. Use when a task enters the flow or its type, scope, or definition of done is unclear.
---

# RTL Task Intake

## When to use

A new task arrives, or an existing task changes type (greenfield, legacy,
IP reuse, HLS) or scope.

## Inputs

- Human request, spec fragment, or existing repository
- Available toolchain and compute budget
- Desired delivery date or milestone

## Procedure

1. Classify the task:
   - `greenfield`: new RTL from a spec.
   - `legacy`: existing RTL needs a fix, refactor, or PPA improvement.
   - `ip_reuse`: integrate an existing IP block.
   - `hls`: generate RTL from a high-level model.
2. Write the one-paragraph brief: what function is needed, who uses it, and
   what "done" means.
3. Fill `scope.in_scope` and `scope.out_of_scope`. Put ambiguous items in
   out-of-scope until confirmed; do not silently include them.
4. Capture constraints: clock domains, target frequency, interfaces, reset
   style, area/power, language, toolchain, compute, and schedule.
5. List the inputs the team must provide: spec, register map, IP source,
   baseline tests, constraints, or a reference model.
6. Identify the first blocking unknown. If it changes the interface or the
   deliverable, it is an S1 open question, not an S0 guess.
7. Write the DoD in testable terms: evidence, regression tier, static checks,
   and acceptance owner.
8. Update `S0_intake/manifest.yaml` and run `python -m rtlctl validate <task>`.

## Checklist

- [ ] Task type and route are explicit.
- [ ] In-scope and out-of-scope are both written.
- [ ] Clock/reset/interface constraints are known or flagged.
- [ ] Inputs and owners are listed.
- [ ] DoD names evidence, not just activity.
- [ ] The first blocking unknown has an owner.

## Outputs

`task.yaml`, `S0_intake/manifest.yaml`, and a short routing recommendation.
