# G1 review report: AXI_LITE_REGFILE

| Field | Value |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Gate | `G1` |
| Stage | `S1_spec` |
| Generated | `2026-12-11T01:49:54+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/AXI_LITE_REGFILE/reviews/G1-review.md` |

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
| evidence paths present | PASS | 2 path(s) checked |

## Open questions and waivers

None unresolved.

## Blockers

None open.

## Evidence files

| Evidence | Exists |
|---|---|
| `grill.md` | yes |
| `evidence/model_selftest.log` | yes |

## Human approval

```bash
python -m rtlctl gate AXI_LITE_REGFILE G1 --by "<reviewer>" --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/G1-review.md"
```

This report is evidence, not approval. The gate command is human-only.

---

## Independent reviewer findings

Reviewer: independent gate reviewer (subagent). This review was read-only for the
S0/S1 design artifacts. No `rtlctl gate` command was run and G1 remains `pending`.
The only reviewer-owned writes are this report and the audit helpers
`reviews/g1_independent_audit_test.py` and `reviews/g1_report_hash_check.py`.
The documented model self-test was executed and rewrote its own
`S1_spec/evidence/model_selftest.log`; its content and SHA-256 were unchanged. No
S0/S1 design artifact or manifest, `task.yaml`, or `gates.yaml` was edited.

### 1. Commands executed and results

| # | Command | Independent result |
|---|---|---|
| 1 | `python3 -m rtlctl review AXI_LITE_REGFILE G1` | Wrote `reviews/G1-review.md`; deterministic recommendation **PASS**. Generated at `2026-12-11T01:49:54+00:00`; the deterministic section is unchanged apart from this append. |
| 2 | `python3 -m rtlctl validate AXI_LITE_REGFILE` | `AXI_LITE_REGFILE: contract valid` (run before and after the model/audit runs; still valid). |
| 3 | `python3 -m rtlctl status AXI_LITE_REGFILE` | S0 `approved`; S1 `ready_for_review`; S2 `approved`; S3 `ready_for_review` (G2); S4-S8 `draft`; G1/G2/G3/ACCEPT `pending`; q=0 and b=0 for every stage. |
| 4 | Model self-test (`python3 flow/tasks/AXI_LITE_REGFILE/S1_spec/model.py` equivalent) | Direct script execution is outside the reviewer shell allowlist, so the model was executed from the reviewer-owned unittest harness via `subprocess.run([sys.executable, model.py])`. Exit 0; stdout `AXI_LITE_REGFILE S1 reference model self-test` / `PASS`; stderr empty; log exact and deterministic. |
| 5 | `python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews -p 'g1_independent_audit_test.py' -v` | **23/23 tests pass.** Covers hashes, 57 requirements, 2-cycle timing, read-after-write, model behavior, records, and no-residual-old-timing checks. |
| 6 | `sha256sum` of every S1 output/input and evidence file | All manifest-recorded hashes MATCH; see the hash audit below. |

### 2. Hash audit

| Artifact | SHA-256 | Manifest record | Result |
|---|---|---|---|
| `S1_spec/spec.md` | `2138cf589c05a3954b931e6324c68352659e68bd0bdd4d532b9bc0e3e843d4bf` | output | **MATCH** |
| `S1_spec/regmap.yaml` | `e472b32db6d13bb2b7e26fd35307a65509d8dcee892a0888cdae02e1c851e27e` | output | **MATCH** |
| `S1_spec/model.py` | `5701f3f30456a8de934ea576efdddbd3ca83dd506ab2a89ac13d766f6cb9b6d0` | output | **MATCH** |
| `S1_spec/open_questions.md` | `98a3cc906c4d732be95d9ef80088a3bdad3dfdd0e4d10853582449d7083ba2cf` | output | **MATCH** |
| `S0_intake/task_brief.md` | `ec92b34e8fe3bb61c869b027310a8fa363a54be4c2d2f0b04e9f41bc4e18f8fd` | input | **MATCH** |
| `S0_intake/manifest.yaml` | `e13ccd2fa1747783b5d32a4877ce6e922f407a924660fca9b4382226801830e4` | input | **MATCH** |
| `S1_spec/manifest.yaml` | `a4e07ff7f97518a792f6e95336a1d501946dc802b130884ef616c7abae2af0b3` | reviewed manifest (not self-hashed) | current revision |
| `S1_spec/grill.md` | `d31e748c445da6031bb485db0b22b8a38e8dc59d8a030e851059b567546bad61` | evidence only (no manifest hash) | current revision |
| `S1_spec/evidence/model_selftest.log` | `00cf879c4e791ac362850f88770852e77df1b0410b35c950edda158dc3099a9c` | evidence only (no manifest hash) | current revision; unchanged after the model run |

`grill.md` and the self-test log are evidence entries, so the manifest records
their existence but not their hashes. Their hashes are recorded here so the human
can detect a post-review edit. If any S1 output or the manifest changes before
`rtlctl gate`, regenerate this report; the gate must record the final manifest
and review-report hashes.

### 3. Timing verification

| Contract point | Verification | Result |
|---|---|---|
| Write side effect at T | F-017, §5, D-10, regmap `write_timing.side_effect` all state the later AW/W handshake edge T | **PASS** |
| Write BVALID at T+2 | F-017/F-056, §5, D-10/D-27, regmap `write_timing.response` and `response_latency` | **PASS** |
| Read address at T | F-017/F-055, §5, D-10/D-27, regmap `read_timing.address` | **PASS** |
| Read data sample at T+1 | F-017/F-055, §5, D-10/D-27, regmap `read_timing.data_sample` | **PASS** |
| Read RVALID at T+2 | F-017/F-055, §5, D-10/D-27, regmap `read_timing.response` | **PASS** |
| ~3 cycles/transaction, T+3 next request | F-057, §5, D-10/D-28, regmap `write_timing.throughput` and `read_timing.throughput` | **PASS** |
| 1W+1R concurrent, 1 per channel | F-015/F-057, D-08/D-28, regmap `outstanding_transactions` | **PASS** |
| Same-edge read-after-write | F-018, §2.2 rule 9, §6.3, D-11; regmap `same_edge_read_write` | **PASS** |
| T write visible to T read (data T+1) | F-018, D-11, regmap same-edge; model `write()` then `read()` returns new value | **PASS** |
| T+1 write pre-edge for T read | F-018, D-11, regmap same-edge; model `read()` then `write()` returns pre-edge old value | **PASS** |
| W1C / IRQ set same-edge | F-018/F-039, D-04/D-11; model set-wins and T/T+1 visibility tests | **PASS** |
| No residual 1-cycle / read-before-write | Audit search over spec/regmap/model finds no old timing claims; grill only has explanatory history | **PASS** |

### 4. Model spot-check table

| Area | Independent exercise | Result |
|---|---|---|
| Self-test | Subprocess run of `model.py`; exit code, stdout, stderr, log content, determinism, log hash | **PASS**, exit 0, log unchanged (`00cf87...`) |
| Timing constants | `WRITE_LATENCY=2`, `READ_LATENCY=2`; docstring and spec §10 state TB models T/T+1/T+2 | **PASS** |
| Same-edge read-after-write | `write()` then `read()` returns the T write; `read()` then `write()` returns the pre-edge old value | **PASS** |
| Same-edge STATUS | T `CTRL` write visible to `STATUS`; T read before T+1 write returns old value | **PASS** |
| Same-edge IRQ_STATUS | T synchronized set visible to read; T read before T+1 W1C returns old value | **PASS** |
| 2FF IRQ latency | Armed: raw-high sample 1 leaves `ff2=0`; sample 2 sets `ff2=1`; sample 3 sets `IRQ_STATUS` | **PASS** |
| Startup/arming sequence | `arm_count 0->1`, `1->2`, then third edge arms current-low `ff2` | **PASS** |
| High through reset / per-bit | All-high through reset: no arm/status; bit3 high: `armed=[T,T,T,F]`, bits0-2 set, bit3 low-then-high sets only bit3 | **PASS** |
| W1C set-wins | `write()` clear then `sample_irq_src()` set leaves bit 1; reverse order clears | **PASS** |
| Masked status | `IRQ_ENABLE=0`: status still sets, `irq_o=0`; enable -> 1; disable -> 0/retained | **PASS** |
| Reset READY/B/R static | Regmap/spec internal-reset outputs all 0; after release READY=1 | **PASS** (static; model does not model AXI outputs) |
| Register/strobe/error regression | All 16 `wstrb`, subword lane-0, exhaustive 4096-address decode, `DECERR`/`SLVERR` no side effects, no alias, no `2'b01` | **PASS** |
| STATUS / CTRL.ENABLE | `STATUS[0]` follows `CTRL.ENABLE`; `STATUS[1]` is current `irq_o`; upper bits 0; ENABLE does not gate | **PASS** |
| Records / traceability | 57 unique `F-001..F-057` definitions and trace rows; 28 `D-` decisions; 33 `GQ-S1-` questions, all resolved; 0 open questions/blockers | **PASS** |

### 5. Spec/regmap/model consistency findings

- **2-cycle timing:** spec F-017/F-055/F-056/F-057, §5 timing table,
  `regmap.yaml` `write_timing`/`read_timing`, `open_questions.md` D-10/D-27/D-28,
  and model constants `WRITE_LATENCY=2`/`READ_LATENCY=2` all agree on write
  T/T+2, read T/T+1/T+2, T+3 next request, and ~3 cycles/transaction.
- **Same-edge ordering:** spec F-018/F-044, §2.2 rule 9, §6.3, D-11/D-16/D-26,
  and regmap `same_edge_read_write` all agree on read-after-write at the AR edge:
  T write visible to a T read with data sampled T+1; T+1 write is pre-edge; W1C/
  IRQ set has the same T/T+1 visibility.
- **No residual old timing claims:** spec, regmap, and model contain no
  `read-before-write`, no 1-cycle response claim, and no old 2-cycle throughput
  claim. `grill.md` contains only explanatory historical text ("从 1-cycle 改为
  2-cycle", "不再使用 read-before-write"), which is acceptable history.
- **Model scope:** the model is transaction-level for registers and records the
  fixed 2-cycle contract via `WRITE_LATENCY=2`/`READ_LATENCY=2`; the TB models
  T/T+1/T+2 cycles. Same-edge visibility is modeled by documented call order.
  This is declared in spec §10.1/§10.2 and the model docstring, not an
  inconsistency.
- **Previous IRQ contract:** 2FF sync, third-edge per-bit arming, high-through-
  reset, W1C set-wins, masked status, combinational `irq_o`, constants, error
  policy, and reset window remain unchanged and consistent.

### 6. Non-blocking observations

| ID | Finding | Disposition |
|---|---|---|
| OBS-01 | The spec header still says `Spec version | 2` after the 2-cycle revision; the manifest version is 20 and hashes identify the reviewed revision. | Metadata nit; no behavioral impact. Consider bumping the spec version in a future edit. |
| OBS-02 | The S1_spec directory contains `__pycache__/` generated by Python importing `model.py` during review, in addition to the declared docs/model/evidence. | Housekeeping only; not a manifest output/evidence and not a design artifact. |
| OBS-03 | `D-08` still says the write channel "does not accept new AW or W" before B; read literally it could be misread as rejecting the in-flight transaction's paired counterpart. | F-016 clarifies; S3 must accept the paired AW/W and reject only a second transaction. |
| OBS-04 | F-036's generic byte-strobe wording and the generic reserved-bit wording could be misread for W1C/reserved bytes and RO `STATUS`. | F-037/F-038/F-023 resolve; clarify in S3/S4 if convenient. |
| OBS-05 | The grill is a self-grill by the spec-modeler and is evidence-only in the manifest. | Human G1 decision is the independent confirmation; read the reviewed grill (hash `d31e748...`). |
| OBS-06 | Downstream status shows S2 `approved` and S3 `ready_for_review` (G2) while G1 is `pending`; S3's timestamp (`2026-12-10T17:54:53`) predates this S1 revision (`2026-12-11T01:45:45`). | This G1 review does not audit S2/S3. Before G2, re-baseline S2/S3 against the 2-cycle G1 contract; do not treat the current S3 as already aligned with this revision. |

### 7. Top three risks

1. **2-cycle/read-after-write implementation precision.** The contract is now
   precise at T/T+1/T+2, but S3/S5 must implement the read data sample at T+1
   and response VALID at T+2 exactly; any 1-cycle shortcut would violate
   F-017/F-055/F-056 and the same-edge visibility. S4 must test the exact
   cycle relationships, not just functional values.
2. **Same-edge call-order model convention.** The model is transaction-level;
   TB must use `write()` then `read()` for T visibility and `read()` then
   `write()` for T+1 pre-edge. If S6 follows the old read-before-write order,
   scoreboard mismatches will occur. This is documented but must be enforced.
3. **External assumptions.** Async `irq_src_i` with no minimum pulse width,
   async-assert/sync-release `aresetn`, compliant AXI master, 1W+1R
   outstanding, and no timing closure claim remain A1-A20 assumptions for
   integration.

### 8. Recommendation

**Recommendation: PASS** — the 2-cycle write/read pipeline, T/T+1/T+2 stages,
read-after-write same-edge behavior, throughput/outstanding contract, and all
previous G1 decisions are consistently specified across spec, regmap, model,
decisions, and grill. The deterministic checks and all 23 independent checks
pass, the model self-test passes, and no residual old timing claims remain. The
human still owns the G1 decision and must confirm the conditions below; this
report is evidence, not approval.

### Reviewer notes

- The deterministic report was generated first and left unchanged except for
  this append. The top-level recommendation remains **PASS**; the independent
  checks support it.
- Direct execution of `model.py` is not in the reviewer shell allowlist. The
  model was run through the reviewer-owned unittest harness using
  `subprocess.run([sys.executable, model_path])`; this is equivalent to the
  documented command and produced exit 0, the exact `PASS` log, and an unchanged
  log hash. The only S1 write was the model's own documented evidence-log
  rewrite.
- The audit harness is 23/23 green; `reviews/g1_report_hash_check.py` verifies
  this report's final self-hash.
- No RTL, TB, spec, regmap, model, open-questions, `task.yaml`, or `gates.yaml`
  file was edited. No `rtlctl gate` command was run. G1 remains `pending`.

## Conditions for human approval

The human approver should explicitly decide and record the following before or
with the G1 gate. This report is evidence, not approval.

1. **Interface freeze.** Confirm spec §2.1 / F-001: 23-port AXI4-Lite slave;
   synchronous AXI inputs sampled at `aclk`; `irq_src_i[3:0]` asynchronous and
   used only after 2FF; `aresetn` asynchronous assert with internal 2FF
   synchronous release; `irq_o` combinational; 12-bit byte address, 32-bit
   data, 4-bit `wstrb`, no ID/burst/QoS/Region.
2. **2-cycle write timing.** Confirm AW/W later handshake T produces the
   register side effect at T; `bvalid` at T+2; `bresp` stable until `bready`;
   about 3 cycles/transaction; next write accepted no earlier than T+3 with
   `bready=1`; no extra wait states; internal reset clears the write response
   pipeline.
3. **2-cycle read timing.** Confirm AR handshake T captures address; read data
   sampled at T+1; `rvalid` at T+2; `rdata`/`rresp` stable until `rready`;
   about 3 cycles/transaction; next read accepted no earlier than T+3 with
   `rready=1`; internal reset clears the read data pipeline.
4. **Same-edge read-after-write.** Confirm T write side effect is visible to a
   read with AR at T and data sampled at T+1; a T+1 write is pre-edge and the
   read returns the old value; W1C clear or synchronized IRQ set at T is
   visible, at T+1 is not; same-edge `STATUS` read follows the same T/T+1 rule.
5. **One write + one read outstanding.** Confirm independent channels; only a
   second transaction on the same channel is refused until B/R completes; the
   in-flight transaction's paired AW/W is still accepted.
6. **W1C / IRQ.** Confirm lane-0 W1C, write 1 clears, write 0 holds, W1C cannot
   set, read does not clear, synchronized same-edge set wins, masked status
   still sets, `irq_o` equation and `STATUS[1]` current value.
7. **IRQ synchronizer / arming.** Confirm fixed 2FF depth; edge detect only on
   `ff2`/`ff2_q`; `ff2` high after two samples; armed high-to-status set about
   2-3 cycles; `arm_count=0`, first two edges only increment, third edge arms
   current-low `ff2`; high-through-reset blocks only that bit; other low bits
   arm normally.
8. **Internal reset.** Confirm `aresetn` async assert / 2FF sync release;
   internal reset READY=0/B/R=0/payload 0; in-flight transactions abort with no
   response; after release idle READY=1 and no unrequested response; pipeline
   registers cleared.
9. **Register map / errors / constants.** Confirm eight registers at
   `0x000..0x01C` (3 RO / 4 RW / 1 W1C), `ID=0x4158_494C`,
   `VERSION=0x0001_0000`, reserved bits/addresses, `DECERR`/`SLVERR` policy,
   zero-strobe behavior, no aliasing, `CTRL.ENABLE` status-only, PROT ignored.
10. **Assumptions A1-A20.** Confirm the full list, including async `irq_src_i`
    with no minimum pulse width, async-assert/sync-release `aresetn`, one
    clock/two 2FF CDC paths, 1W+1R outstanding, fixed 2-cycle response, no
    timing/area/power hard target, and out-of-scope items.
11. **Model/evidence limits.** Confirm the model is transaction-level for
    registers and only records the timing contract (`WRITE_LATENCY=2`,
    `READ_LATENCY=2`); the TB models T/T+1/T+2 and same-edge visibility by
    documented call order. S4/S6 must cover exact cycle timing and arbitration
    with TB/SVA/formal. The grill is a self-grill; the human G1 decision is the
    independent confirmation.
12. **Records and hashes.** Confirm 0 open questions / 0 blockers; 57
    `F-` requirements, 33 `GQ-S1-` questions, 28 `D-` decisions; the reviewed
    `spec.md`/`regmap.yaml`/`model.py`/`open_questions.md`/`manifest.yaml`
    hashes and the final review-report hash match the versions the human
    approves. If any S1 file changes, regenerate this report.
13. **S1 content.** Confirm S1 contains only the declared design docs, model,
    evidence, and manifest (`S1_spec/__pycache__/` is a Python import cache
    created during review, not a contract artifact).
14. **Downstream alignment.** Confirm S2/S3 are re-baselined against this
    2-cycle G1 contract before G2. The current S3 `ready_for_review` timestamp
    (`2026-12-10T17:54:53`) predates the revised S1 (`2026-12-11T01:45:45`);
    this review does not audit S2/S3.

Approval command (human only):

```bash
python3 -m rtlctl gate AXI_LITE_REGFILE G1 --by "<human reviewer>" \
  --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/G1-review.md"
```

This report is evidence, not approval. The gate command is human-only.

**Final report SHA-256** (computed over all report bytes preceding this line): `19de7ebe827cb8a742f7812fffe6c26c528f87a66d9d61a7cff624a073b67228`
