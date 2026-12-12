# RTL design interview: TASK_ID

> Filled by `design-interviewer` at S0; one user answer per row.
> The table header stays English; question/answer/decision text follows
> `doc_language.design`. `Status` is `resolved` or `waived`; use `open` for
> unresolved items and mirror them into the S0 manifest `open_questions`.
> A `waived` row needs a human owner and a recorded waiver reason.

| Field | Value |
|---|---|
| Task | `TASK_ID` |
| Stage | `S0_intake` |
| Interviewer | `design-interviewer` |
| Design language | `en` |
| Last updated | `YYYY-MM-DDTHH:MM:SS+00:00` |

## Interview record

| ID | Question | Answer | Decision | Status | Owner | Affects |
|---|---|---|---|---|---|---|
| DI-001 | What is the most important user scenario for this block? |  |  | open | user | S1/F-xxx |
| DI-002 | What behavior must never happen? |  |  | open | user | S1/F-xxx |
| DI-003 | Which interface, register, or reset assumption is most likely wrong? |  |  | open | user | S1/S3 |
| DI-004 | Which error, boundary, or concurrency case must be covered first? |  |  | open | user | S4 |
| DI-005 | What evidence would convince you the design direction is correct? |  |  | open | user | G1/G3 |

## Open items

- If an `open` row exists, list its affected requirement/stage and who must
  answer it here; mirror it into `S0_intake/manifest.yaml` `open_questions`.

## Review points

- G1: interview rows are resolved/waived and S1 matches the decisions.
- G2: the microarchitecture has not drifted from the S0 direction; add rows if
  it changes.
- G3: must-pass scope and evidence expectations still match the user's
  acceptance criteria.
