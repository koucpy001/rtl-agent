---
name: RTL Gate Review
description: Review G1/G2/G3/ACCEPT evidence, check traceability and gate order, and prepare a human approval packet. Use when a stage is ready_for_review or a gate is requested.
---

# RTL Gate Review

## When to use

A stage declares `ready_for_review`, or a human asks whether a gate can be
approved.

## Gate meanings

| Gate | Stage | Question |
|---|---|---|
| G1 | S1 | Is the specification unambiguous, testable, and frozen? |
| G2 | S3 | Is the microarchitecture implementable and consistent with S2? |
| G3 | S4 | Does every spec feature have a credible verification method and evidence path? |
| ACCEPT | S8 | Is the delivered evidence sufficient, with gaps explicitly waived? |

## Procedure

1. Check gate order: G1 -> G2 -> G3 -> ACCEPT. A later gate cannot be
   approved while an earlier one is pending.
2. Generate the deterministic review report:

   ```bash
   python -m rtlctl review <task> <GATE>
   ```

   Read `flow/tasks/<task>/reviews/<GATE>-review.md`. If it says `FAIL`, send
   the stage back; do not prepare an approval packet.
3. Read the stage manifest. Verify status, owner, outputs, assumptions, open
   questions, and blockers.
4. Verify every output exists and is the version being reviewed. Re-run
   `python -m rtlctl validate <task>`.
5. Check traceability:
   - G1: every requirement has an ID and source; no hidden TBD.
   - G2: every F-xxx maps to a module and a verification hook.
   - G3: every F-xxx maps to VF-xxx and at least one evidence type.
   - ACCEPT: every must-pass VF-xxx has evidence or an approved waiver.
6. Look for the common failure modes: interface drift, test weakening,
   coverage gaming, formal over-constraining, and "passes because nothing was
   checked".
7. Add a short `Reviewer notes` section to the report if you found something
   the deterministic checks cannot see. Do not change a `FAIL` to `PASS`
   without new evidence.
8. Hand the report and approval packet to the human. The human runs
   `rtlctl gate ... --review-report reviews/<GATE>-review.md`; the agent does
   not approve.

## Report format

The report must contain:

- task, gate, stage, generated time, reviewer, recommendation;
- deterministic checks table (PASS/FAIL with detail);
- unresolved questions and open blockers;
- evidence files and whether each exists;
- the human approval command with `--review-report`;
- a clear statement that the report is evidence, not approval.

## Checklist

- [ ] Previous gates are approved.
- [ ] No open question changes the interface or deliverable.
- [ ] No blocker is still open.
- [ ] Evidence is reproducible, not just asserted.
- [ ] Waivers have a rationale and a human owner.
- [ ] The packet states what is *not* covered.

## Red flags

- The stage was marked ready before its required outputs existed.
- A test was relaxed to match current RTL behavior.
- Coverage excludes the hard cases by construction.
- A formal proof assumes away the property it is supposed to prove.
