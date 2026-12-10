# G2 review report: AXI_LITE_REGFILE

| Field | Value |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Gate | `G2` |
| Stage | `S3_microarch` |
| Generated | `2026-12-10T17:56:39+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/AXI_LITE_REGFILE/reviews/G2-review.md` |

## Recommendation

**PASS**

Deterministic checks pass. The human reviewer must still inspect the evidence and approve the gate explicitly.

## Deterministic checks

| Check | Result | Detail |
|---|---|---|
| task.yaml present | PASS | ok |
| stage directory present | PASS | ok |
| manifest present | PASS | ok |
| previous gates approved | PASS | ok |
| gate not already approved | PASS | ok |
| stage ready_for_review | PASS | status=ready_for_review |
| contract validation | PASS | ok |
| no open blockers | PASS | ok |
| no unresolved questions or waivers | PASS | ok |
| required outputs present | PASS | ok |
| context paths present | PASS | ok |
| design grilling record | PASS | grill.md present |
| evidence paths present | PASS | 4 path(s) checked |

## Open questions and waivers

None unresolved.

## Blockers

None open.

## Evidence files

| Evidence | Exists |
|---|---|
| `grill.md` | yes |
| `microarch.md` | yes |
| `timing.md` | yes |
| `coding_plan.md` | yes |

## Human approval

```bash
python -m rtlctl gate AXI_LITE_REGFILE G2 --by "<reviewer>" --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/G2-review.md"
```

This report is evidence, not approval. The gate command is human-only.

---

## Independent reviewer findings

Reviewer: independent gate reviewer (subagent). This is a re-review after the
S3 owner fixed the three findings from the previous G2 review. The review was
read-only for S0-S3 design artifacts. No `rtlctl gate` command was run and G2
remains `pending`. The only reviewer-owned writes are this report and the
audit helpers `reviews/g2_independent_audit_test.py`,
`reviews/g2_control_model_test.py`, and `reviews/g2_report_hash_check.py`.
No `rtlctl report` command was run. No S0-S3 design artifact, `task.yaml`, or
`gates.yaml` was edited.

### 1. Commands executed and results

| # | Command | Independent result |
|---|---|---|
| 1 | `python3 -m rtlctl review AXI_LITE_REGFILE G2` | Wrote `reviews/G2-review.md`; deterministic recommendation **PASS**. |
| 2 | `python3 -m rtlctl validate AXI_LITE_REGFILE` | `AXI_LITE_REGFILE: contract valid`. |
| 3 | `python3 -m rtlctl status AXI_LITE_REGFILE` | S0/S1/S2 `approved`; S3 `ready_for_review`; S4-S8 `draft`; G1 `approved`; G2/G3/ACCEPT `pending`; q=0, b=0 for every stage. |
| 4 | `sha256sum` of every S3 output | All four new manifest hashes **MATCH**; see §2. |
| 5 | `sha256sum` of every S3 input | All six S1/S2 input hashes **MATCH**; unchanged from G1. |
| 6 | `sha256sum` of `S1_spec/manifest.yaml`, `reviews/G1-review.md` | Both still match the G1 approval record in `gates.yaml`. |
| 7 | `python3 -m unittest discover -s .../reviews -p 'g2_independent_audit_test.py' -v` | **23/23 pass**: manifest/hash checks, G1 currency, S3-only-docs, 54-row F traceability, new hooks/assertions, FSM recovery text, W1C truth-table text, equations, arming, reset, 1-cycle, lint/synth, grill, gate order. |
| 8 | `python3 -m unittest discover -s .../reviews -p 'g2_control_model_test.py' -v` | **16/16 pass**, including `test_w1c_set_wins` (status=0, rising=0xF, clear=0xF -> 0xF) and illegal-state recovery for 101, 011, 110, and 111. |

### 2. Hash audit

| Artifact | SHA-256 | Manifest record | Result |
|---|---|---|---|
| `S3_microarch/microarch.md` | `90248d9226c6a919a2c0d303ff985dee16ced5eaebf920674b0524912b30223f` | output | **MATCH** |
| `S3_microarch/fsm.md` | `084a4f65316b5c2e35726e46d285ecee0074f04a460e9bfebbcfdc29c944ad96` | output | **MATCH** |
| `S3_microarch/timing.md` | `89b0128c01550fdae8991f21f342b637bfcf31a1aaf7fa6aa8ec3480e1eab8d1` | output | **MATCH** |
| `S3_microarch/coding_plan.md` | `bbd901f4a3a2a8bb049bc299000f34b7057b78334dcdf78c46286fc77c9a2abf` | output | **MATCH** |
| `S1_spec/spec.md` | `c0ab07d6f477aeba1746cf7fd588a175fa46f16d157fc5711200ccfcf9a15e76` | input | **MATCH** |
| `S1_spec/regmap.yaml` | `9ec2f9142dcef8048eef18e578661f911204338684fb8b19d592b110f96b137d` | input | **MATCH** |
| `S1_spec/model.py` | `ec4890e0407a05f11194e72c711673b80cf9cf3003c7b3eb48146d47372fafc7` | input | **MATCH** |
| `S1_spec/open_questions.md` | `0025b973a62c95386cc644c774b4d0652c8dce27c857cb0d25054ccc18d7064e` | input | **MATCH** |
| `S2_arch/architecture.md` | `5d74c547d45d85f1f9c2290775968a1eec564ef5db5c5b6d91b7f31a4335ca3e` | input | **MATCH** |
| `S2_arch/decision.md` | `5aa31c244b8b2e88f30cc38ed13b9830636a25159f0e377fe8fd1cf2c1ddca65` | input | **MATCH** |
| `S3_microarch/grill.md` | `a93e2db94375c7244840cbf8a576bf8d0a1ee4b33ae03d55d798e405cd97d347` | evidence only | current revision |
| `S3_microarch/manifest.yaml` | `9594e12c75834c369a9b2d7b67ca805bd63f50b6dc6baaf69e2fde70ae4e19c8` | reviewed manifest | current revision |
| `S1_spec/manifest.yaml` | `e05f177436f9ae7d8b0abea845782152a7359a988660ab8cb3b8dc8a57acd06d` | G1 gate `manifest_sha256` | **MATCH** |
| `reviews/G1-review.md` | `0342b03cc85ebcbaf08427095cba4e31e094b686edf31cb5ae41be0f5f8dfb87` | G1 gate `review_sha256` | **MATCH** |

`grill.md` is evidence-only. The `task.yaml` and `gates.yaml` context paths
exist. Any edit to an S3 output invalidates this report and must trigger a fresh
`rtlctl review`.

### 3. Disposition of the previous findings

| ID | Previous finding | Disposition |
|---|---|---|
| **G2-F-01** | W1C formula was clear-wins: `(status \| rising) & ~clear`. | **FIXED.** `microarch.md` §6.4/§9.1/§9.4, `timing.md` path 5, `coding_plan.md` §2.4/§5.2/§8, the manifest assumption, and `grill.md` GQ-S3-08 now use `irq_status_q <= (irq_status_q & ~irq_clear) \| irq_rising`. No old `(status \| rising) & ~clear` or `~wr_data[3:0]` text remains in S3. Truth table: status=0, rising=0xF, clear=0xF -> `(0 & ~0xF) \| 0xF = 0xF`; `test_w1c_set_wins` passes. |
| **G2-F-02** | `fsm.md` §7.2 / GQ-S3-15 overstated the drain of single-pending illegal states. | **FIXED.** `fsm.md` now states 101 -> `W_AW_PENDING` (wait for W), 011 -> `W_W_PENDING` (wait for AW), 111 -> one write after B, and no deadlock. GQ-S3-15 matches. Cycle model tests for 101/011/110/111 pass. |
| **G2-F-03** | F-008/F-040/F-047 hook mappings were weak; F-003 hook description was thin. | **FIXED.** `VH-PROT-01`, `VH-EN-01`, `VH-ERR-01` are defined in `coding_plan.md` §5.1 with assertions `A-PROT-01`, `A-EN-01`, `A-ERR-01` and coverage points; `VH-RST-01` is strengthened. Traceability rows for F-003/F-008/F-040/F-047 point at these hooks. |

### 4. FSM and datapath findings

- Same-cycle AW+W, AW-first, and W-first each produce one write; pending capture
  and write-fire priority are unchanged and consistent.
- B/R backpressure, reset READY=0/abort, READY/VALID independence, same-cycle
  `wr_valid`/`rd_valid`, 1-cycle response, read-before-write, W1C lane-0
  behavior, masked-status set, per-bit arming, `irq_o` gating, and `STATUS[1]`
  remain consistent with G1/S2.
- The corrected W1C expression is a set-priority expression:
  `(status & ~clear) | rising`. It matches S2 `architecture.md` §8.8 and the
  S1 model's write-then-sample order.
- No RTL, TB, SVA, or formal scripts were written; S3 contains only
  `microarch.md`, `fsm.md`, `timing.md`, `coding_plan.md`, `grill.md`, and
  `manifest.yaml`. S5/S6 contain only their manifests.

### 5. Minor observation (non-blocking)

`microarch.md` still has `Version | 2` in its header while the S3 manifest is
`version: 3`. This is document metadata only and does not affect the
microarchitecture, traceability, or gate evidence. The owner may bump it for
consistency; no G2 action is required.

### 6. Recommendation

**Recommendation: PASS** — G2-F-01, G2-F-02, and G2-F-03 are fixed; all
deterministic checks and independent checks pass; the hashes match the reviewed
manifest. The human still owns the G2 approval decision.

### 7. Conditions for human approval

Before approving G2, the human should confirm:

1. The corrected set-priority W1C formula in §3 is the intended microarchitecture
   freeze, consistent with G1 F-039 and the S1 model.
2. `python3 -m rtlctl validate AXI_LITE_REGFILE` remains `contract valid` and
   the report contains the final hashes above.
3. The G2 review report hash recorded by `rtlctl gate` is the hash of this final
   report (see the final line), and the S3 manifest hash is
   `9594e12c75834c369a9b2d7b67ca805bd63f50b6dc6baaf69e2fde70ae4e19c8`.
4. The interface/register map remains unchanged from G1 and the module
   boundaries/CDC placement remain unchanged from S2.
5. S3 remains docs-only and no RTL/TB has been written before G2 approval.
6. The optional `microarch.md` header version bump is accepted as non-blocking
   or requested from the owner.

Human approval command (human-only):

```bash
python3 -m rtlctl gate AXI_LITE_REGFILE G2 --by "<human reviewer>" \
  --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/G2-review.md"
```

This report is evidence, not approval. The gate command is human-only.

**Final report SHA-256** (computed over all report bytes preceding this line): `47e33f5d6abd37790e043f83f4f241838a9ff66c8b7ef80a9dfb1983a63d9727`
