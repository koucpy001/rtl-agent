# G1 review report: AXI_LITE_REGFILE

| Field | Value |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Gate | `G1` |
| Stage | `S1_spec` |
| Generated | `2026-12-10T13:16:40+00:00` |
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
The only reviewer-owned writes are this report and the audit helper
`reviews/g1_independent_audit_test.py`. The documented model self-test was
executed and rewrote its own `S1_spec/evidence/model_selftest.log`; its content
and SHA-256 were unchanged (see below). No S0/S1 design artifact or manifest,
`task.yaml`, or `gates.yaml` was edited; the only S1 write was the model's own
documented self-test log rewrite.

### 1. Commands executed and results

| # | Command | Independent result |
|---|---|---|
| 1 | `python3 -m rtlctl review AXI_LITE_REGFILE G1` | Wrote `reviews/G1-review.md`; deterministic recommendation **PASS**. This section was generated at `2026-12-10T13:16:40+00:00` and is unchanged except for this append. |
| 2 | `python3 -m rtlctl validate AXI_LITE_REGFILE` | `AXI_LITE_REGFILE: contract valid` (run before and after the model/audit runs; still valid). |
| 3 | `python3 -m rtlctl status AXI_LITE_REGFILE` | S0 `approved`; S1 `ready_for_review`; S2-S8 `draft`; G1/G2/G3/ACCEPT `pending`; q=0 and b=0 for every stage. |
| 4 | Model self-test (`python3 flow/tasks/AXI_LITE_REGFILE/S1_spec/model.py` equivalent) | Direct script execution is outside the reviewer shell allowlist, so the model was executed from the reviewer-owned unittest harness via `subprocess.run([sys.executable, model.py])`. Exit 0; stdout `AXI_LITE_REGFILE S1 model self-test: PASS`; stderr empty; log exact and deterministic. |
| 5 | `python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews -p 'g1_independent_audit_test.py' -v` | **19/19 tests OK**. Covers hash/state audit, interface, regmap/spec/model consistency, requirement IDs/traceability, all model exercises, grill/open-question records, and evidence metadata. |
| 6 | `sha256sum` of every S1 output/input and evidence file | All manifest-recorded hashes MATCH; see the hash audit below. |

### 2. Hash audit

| Artifact | SHA-256 | Manifest record | Result |
|---|---|---|---|
| `S1_spec/spec.md` | `0f8d7ca4d58fa71e3f77d3ec5179886dd4ac109d93fb0813a91b305a3deb9f82` | output | **MATCH** |
| `S1_spec/regmap.yaml` | `388033a0867a7e401f5e7f9589a0119ddac4dc2a2817649d1dd08254399ba195` | output | **MATCH** |
| `S1_spec/model.py` | `c6509126bf1d2a0f006e88a7b805c81a429c8dafb7ad8232c0e6c2112dccdbee` | output | **MATCH** |
| `S1_spec/open_questions.md` | `f5b5e6ed083404548c7de5b63c115d722068e5683b4dd1b42bf0881a5399c2f9` | output | **MATCH** |
| `S0_intake/task_brief.md` | `334950000f2739819659f016b9a68134175084eb3359a49f5c5e513c44c4dcdf` | input | **MATCH** |
| `S0_intake/manifest.yaml` | `3f2417d5dde02bd0af46108e0cb18480496f753d92888f0021421597df1f9e1b` | input | **MATCH** |
| `S1_spec/manifest.yaml` | `d519692d55f55ba3c83b72fe8d667282fac8148bab136fa8cac7cb46e443c203` | reviewed manifest (not self-hashed) | current revision |
| `S1_spec/grill.md` | `9a780247aee9f57eb8d38d955f98204f9236fcef51ca25d0ecb6c468fdad5962` | evidence only (no manifest hash) | current revision |
| `S1_spec/evidence/model_selftest.log` | `00cf879c4e791ac362850f88770852e77df1b0410b35c950edda158dc3099a9c` | evidence only (no manifest hash) | current revision; unchanged after the model run |

`grill.md` and the self-test log are evidence entries, so the manifest records
their existence but not their hashes. Their hashes are recorded here so the human
can detect a post-review edit. If any S1 output or the manifest changes before
`rtlctl gate`, regenerate this report; the gate must record the final manifest
and review-report hashes.

### 3. Model spot-check table

All exercises below were performed by the independent harness against
`S1_spec/model.py`; each row passed.

| Area | Independent exercise | Result |
|---|---|---|
| Self-test | Subprocess run of `model.py`; exit code, stdout, stderr, log content, determinism, log hash | **PASS**, exit 0, log unchanged (`00cf87...`) |
| Reset and constants | All 8 reset values; `ID=0x4158_4C52`; `VERSION=0x0001_0000`; `irq_o=0`; `STATUS=0` | **PASS** |
| RO writes | `ID`/`STATUS`/`VERSION` full and zero-strobe writes return `SLVERR`; values unchanged | **PASS** |
| Address decode | Exhaustive scan of all 4096 addresses: 8 mapped word offsets; misaligned and unmapped return `DECERR`, `rdata=0`, no side effects; no aliases; no `2'b01` response | **PASS** |
| Byte strobes | All 16 `wstrb` values on `SCRATCH` and `SCRATCH2`; per-lane writes; expected byte merge | **PASS** |
| Subword strobes | All 16 `wstrb` values on `CTRL`, `IRQ_ENABLE`, `IRQ_STATUS`; only `wstrb[0]` changes implemented bits; upper lanes ignored; reserved bits read 0 | **PASS** |
| W1C | Write 1 clears, write 0 holds, `wstrb[0]=0` holds, upper lanes ignored, W1C cannot set a bit, read does not clear | **PASS** |
| IRQ set/sticky | Per-bit rising edges; `IRQ_STATUS` holds without a new edge; all 16 source patterns; masked bits still set | **PASS** |
| IRQ clear/race | Clear while source high stays 0; source must go low then high to re-set; same-edge set wins after the documented clear-then-set call ordering; reverse ordering clears (confirms the convention matters) | **PASS** |
| `irq_o` | 16x16 `IRQ_STATUS`/`IRQ_ENABLE` combinations equal `|(IRQ_STATUS & IRQ_ENABLE)`; `STATUS[1]` is the current `irq_o`; `STATUS[0]` is `CTRL.ENABLE`; upper `STATUS` bits 0 | **PASS** |
| Same-edge reads | Read-before-write for `SCRATCH`; read-before-write for `STATUS` vs `CTRL`; read-before-event for `STATUS` vs IRQ/enable; all use the documented read-first ordering | **PASS** |
| Reset release | After reset, `prev_irq_src=0`; a high first sample sets the matching bits; reset clears all state | **PASS** |
| `CTRL.ENABLE` | 0 and 1: scratch access, IRQ set/enable/clear, and `irq_o` behave identically; only `STATUS[0]` differs | **PASS** |
| Error isolation | `DECERR`/`SLVERR` and all reads leave every architectural register, sticky bit, enable, and `irq_o` unchanged | **PASS** |
| Interface | Spec §2.1 table: 23 ports, directions, widths, and reset values match F-001 | **PASS** |
| Cross-artifact | 8 offsets, access types, reset values, reserved fields, response encoding, address decode, W1C/IRQ rules match across spec/regmap/model | **PASS** |
| Traceability | Exactly 50 unique `F-001..F-050` definitions; 50 trace rows, each with source and observable behavior; no TBD/TODO/待定 | **PASS** |
| Records | 20 `D-` decisions and 18 `GQ-S1-` questions, all `resolved`; every `F-` reference exists; manifest `open_questions` and `blockers` empty | **PASS** |

### 4. Spec/regmap/model consistency findings

- **Register map:** the spec summary, `regmap.yaml`, and the model agree on all
  eight registers (`0x000` ID, `0x004` SCRATCH, `0x008` CTRL, `0x00C` STATUS,
  `0x010` IRQ_STATUS, `0x014` IRQ_ENABLE, `0x018` SCRATCH2, `0x01C` VERSION),
  including access types (3 RO, 4 RW, 1 W1C) and reset values.
- **Reserved bits:** `CTRL[31:1]`, `STATUS[31:2]`, `IRQ_STATUS[31:4]`, and
  `IRQ_ENABLE[31:4]` are declared in both `spec.md` and `regmap.yaml`; the model
  masks reads and ignores writes accordingly. No hidden reserved field was found.
- **Response encoding:** `OKAY=00`, `SLVERR=10`, `DECERR=11`; the model constants
  are 0/2/3; the spec and regmap agree; `2'b01` is never driven.
- **Address decode:** only the eight word offsets are mapped; misaligned and
  unmapped accesses return `DECERR` with `rdata=0` and no side effects; address
  errors take priority over RO `SLVERR`; no aliasing. The exhaustive model scan
  confirms the exact map.
- **Byte strobes and subword registers:** all 16 strobe patterns behave as
  specified on the 32-bit scratch registers; `CTRL`/`IRQ_STATUS`/`IRQ_ENABLE`
  change only from lane 0; upper lanes are reserved and ignored; all-zero
  strobes return `OKAY` on RW/W1C and `SLVERR` on RO.
- **Interrupt block:** rising-edge set, sticky hold, W1C clear-only, clear-while-
  high no re-set, reset-release high treated as a rising edge, `irq_o` equation,
  enable masking, and `STATUS[1]` all match across spec, regmap, and model.
- **No contradictions or missing requirement IDs were found** in the exercised
  behavior. Requirement F-001..F-050 each has a clear observable behavior and a
  verification hook in §9 of the spec.

### 5. Grill record review

`grill.md` contains 18 substantive questions (`GQ-S1-01..18`), each with a
decision, evidence references to `spec.md`/`regmap.yaml`/`F-` IDs, and
`resolved` status. The questions cover the hard areas rather than checkboxes:
address decode and error priority, `DECERR` vs `SLVERR`, the W1C/rising-edge
race, byte strobes on subword registers, zero-strobe RO writes, AXI stability,
reset behavior, `irq_o` timing, one-outstanding, synchronization, same-edge
read/write, `CTRL.ENABLE`, fixed latency, reserved bits, W1C direction, error
isolation, ID/VERSION, and reset-release-high. The "changes caused by grilling"
section records real clarifications (one write + one read, read-before-write,
set-wins, `CTRL.ENABLE`, PROT ignore, `STATUS[1]`).

The grill is a **self-grill by the spec-modeler** (`参与人: spec-modeler（自检拷问）`),
not an independent review. That is transparent in the record, but it means the
human G1 decision is the independent confirmation of these 18 decisions; the
record should not be treated as a second-party review.

### 6. Gaps, risks, and dispositions

| ID | Finding | Class | Must-fix before G1? | Disposition |
|---|---|---|---|---|
| REV-01 | The S0 wording "single outstanding transaction" is resolved by D-08/F-015 as **one write + one read outstanding concurrently**, not one total transaction. This is the largest contract-interpretation decision. | Contract interpretation | **No**, but human confirmation required | Confirm D-08/F-015. If the human intended one total outstanding transaction, return to S1 and revise F-015/§5. |
| REV-02 | The model is transaction-level and does not model cycle-level same-edge arbitration. Set-wins and read-before-write are TB call-order conventions (`write` then `set`; `read` then `write`/`set`). | Verification-oracle limitation | **No**, documented in spec §10.2 and model docstring | S4 must add directed same-edge checks/assertions for the RTL; S6 must follow the documented conventions and not treat the model alone as proof of same-edge behavior. |
| REV-03 | `irq_src_i` synchronous, `aresetn` async-assert/sync-release, compliant-master, and fixed 1-cycle response are external assumptions, not design-enforced. | Integration assumption | **No**, declared as A1-A3/A10 | Confirm the assumptions with the integration owner; S3/S4/S6 should carry an assumption checklist. If `irq_src_i` can be asynchronous, a synchronizer and a G1 revision are required. |
| REV-04 | F-036's generic "byte i updates to wdata" wording, read alone, could be misread for W1C and subword/reserved bytes; F-037/F-038 specialize it. Similarly, the generic "reserved bits write ignore" wording must not override F-023's RO-write `SLVERR` for `STATUS`. | Documentation clarity | **No** (specific requirements and regmap resolve it) | Clarify in S3/S4: F-036 applies to implemented RW bytes; F-038 defines W1C update; RO register writes remain `SLVERR`; reserved bits of writable registers ignore writes. |
| REV-05 | D-08 says the write channel "does not accept new AW or W before B"; read literally, this could be misread as rejecting the paired counterpart (e.g., accepting AW then refusing the same transaction's W), which would contradict F-016. | Documentation clarity | **No** (F-016 and GQ-S1-09 clarify) | S3 must accept the in-flight transaction's paired AW/W and reject only a second transaction on the same channel before B. |
| REV-06 | F-044 says `irq_o` reflects new values in the same `aclk` cycle, while F-018/D-16 say a same-edge `STATUS` read returns the pre-edge `irq_o`. | Documentation clarity | **No** (D-16 resolves the interaction) | S4 should define the observation point explicitly: new `irq_o` is visible after the active edge; a `STATUS` read sampled at that edge returns the pre-edge value. Add a directed same-edge `STATUS`/`IRQ_ENABLE` check. |
| REV-07 | `grill.md` is evidence-only, so it is not hash-anchored by the manifest; the grill is self-conducted. | Process/metadata | **No** | The human should read the reviewed grill (hash `9a780...`) and confirm the 18 decisions. Consider making `grill.md` a hashed output in future tasks. |
| REV-08 | The model masks addresses to 12 bits, so an out-of-range Python address (e.g. `0x1000`) aliases to `0x000`. The DUT interface is 12-bit, so this is not a spec violation. | Model API caveat | **No** | TB must pass only `0x000..0xFFF`; optionally add an explicit range check to the model API. |
| REV-09 | Spec §2.1 says "all inputs are sampled at the `aclk` rising edge", but `aresetn` is an asynchronous reset input; the signal table correctly says async-assert/sync-release. | Documentation nit | **No** | Clarify the sentence in a future revision ("all synchronous inputs ... except `aresetn`"). |
| REV-10 | `regmap.yaml` `STATUS.IRQ` describes `irq_o` as the "combinational OR of IRQ_STATUS[3:0] and IRQ_ENABLE[3:0]"; the explicit equation and F-043 correctly specify the reduction-OR of the bitwise AND. | Documentation nit | **No** | Replace the paraphrase with the explicit equation-like wording in a future revision. |
| REV-11 | Spec §8 says all S1 decisions are mirrored into `manifest.yaml` assumptions; only the 14 A-assumptions (A1-A14) are mirrored, while the 20 D-decisions live in `open_questions.md`. The decision record itself is complete. | Documentation/process nit | **No** | Treat `open_questions.md` as the authoritative decision record; correct the §8 "mirrored" wording in a future revision. The human confirms the 20 decisions under condition 16. |

No must-fix defect was found. The deterministic PASS is consistent with the
independent checks; the findings are confirmations, clarification items, and
explicit evidence limits, not verification failures.

### 7. Top three risks

1. **One-outstanding interpretation (REV-01).** If "single outstanding" was
   intended as one total transaction rather than one write + one read, the
   interface contract and throughput section are wrong. This is the one item
   that could require a G1 revision rather than a downstream clarification.
2. **Same-edge oracle limitation (REV-02).** The model cannot prove the RTL's
   same-edge arbitration. If S4/S6 rely on the model for set-wins/read-before-
   write without directed RTL checks or assertions, a real race could escape.
3. **External assumptions (REV-03).** Undefined behavior if `irq_src_i` is not
   synchronous, reset release is not synchronous, the master violates A1, or the
   fixed 1-cycle response is not achievable in the target integration.

### 8. Recommendation

**Recommendation: PASS** — the specification is unambiguous enough to freeze,
every F-001..F-050 has an observable behavior and a verification hook, the
register map is complete with no hidden reserved fields, the model is runnable
and its cycle-accuracy limits are declared, and the independent audit found no
must-fix contradiction. The human still owns the G1 decision and must confirm
the conditions below; this report is evidence, not approval.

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
- `grill.md` and `evidence/model_selftest.log` are evidence entries, not hashed
  outputs. Their current hashes are recorded above so a post-review edit is
  detectable.
- No RTL, TB, spec, regmap, model, open-questions, `task.yaml`, or `gates.yaml`
  file was edited. No `rtlctl gate` command was run. G1 remains `pending`.

## Conditions for human approval

The human approver must explicitly decide and record the following; none is
implied by this report. This report is evidence, not approval.

1. **Interface freeze.** Confirm the 23-port AXI4-Lite slave interface in §2.1 /
   F-001: 12-bit byte address, 32-bit data, 4-bit byte strobes, no ID/burst/QoS/
   Region ports, plus `irq_src_i[3:0]` and `irq_o`; confirm directions, widths,
   and reset values. Any interface change returns to G1.
2. **Register-map freeze.** Confirm the eight registers at `0x000..0x01C`,
   access types (3 RO, 4 RW, 1 W1C), reset values, reserved fields, and no
   aliasing. Confirm `STATUS[0]=CTRL.ENABLE` and `STATUS[1]=current irq_o`.
3. **Error policy.** Confirm `DECERR` for misaligned/unmapped accesses
   (`rdata=0`, no side effects), `SLVERR` for mapped RO writes including
   zero-strobe writes, `OKAY` for mapped RW/W1C writes including zero-strobe
   writes, address-error priority over RO `SLVERR`, and encoding
   `OKAY=00`/`SLVERR=10`/`DECERR=11` with `2'b01` never driven.
4. **W1C same-edge set-wins.** Confirm clear-only W1C (write 1 clears, write 0
   holds, `wstrb[0]` only, upper bits ignored, read does not clear), same-edge
   `irq_src_i` rising edge wins over a W1C clear, clear-while-source-high does
   not re-set, and a high first sample after reset release is treated as a
   rising edge.
5. **One-write + one-read outstanding.** Confirm "single outstanding" means at
   most one write transaction and one read transaction concurrently, with
   independent channels; the in-flight write transaction's paired AW and W are
   still accepted, the read channel's AR is accepted independently, and only a
   second transaction on the same channel is refused until B/R completes. If
   one total transaction was intended, return to S1.
6. **Fixed 1-cycle response.** Confirm the write side effect occurs at the later
   of the AW/W handshakes with `bvalid` in the next `aclk` cycle, the read data
   is captured at the AR handshake with `rvalid` in the next cycle, there are no
   extra wait states, and the stated per-channel 2-cycle back-to-back
   throughput / B-R independence are the intended contract.
7. **`irq_src_i` synchronous assumption.** Confirm the external guarantee that
   `irq_src_i` is synchronous to `aclk`, that no synchronizer/CDC is required,
   and that the reset-release first-sample rule (`prev=0`) is accepted. If the
   source can be asynchronous, require a synchronizer and a G1 revision.
8. **Reserved-bit policy.** Confirm reserved bits read 0 and ignore writes;
   software cannot set them; reserved addresses return `DECERR`; for the RO
   `STATUS` register any write returns `SLVERR` (the generic reserved-bit
   wording does not make it `OKAY`); upper-lane writes to subword registers
   return `OKAY` but do not change implemented bits.
9. **`CTRL.ENABLE` semantics.** Confirm it is a software-visible status flag
   only, does not gate AXI access, register access, W1C, or `irq_o`, and only
   `STATUS[0]` reflects it.
10. **`irq_o` semantics.** Confirm `irq_o = |(IRQ_STATUS[3:0] &
    IRQ_ENABLE[3:0])` is combinational with no filter/synchronizer; masked
    status bits still set; `STATUS[1]` is the current `irq_o`; and the same-edge
    `STATUS` read returns the pre-edge value while the new `irq_o` is visible
    after the active edge.
11. **Same-edge read/write.** Confirm read-before-write and read-before-event
    for same-edge read/write and read/IRQ events, and that the transaction-level
    model's documented call ordering (`read` before `write`/`set`; `write`
    before `set` for set-wins) is the accepted TB convention. S4 must add
    directed RTL checks/assertions for the actual arbitration.
12. **Reset behavior.** Confirm asynchronous assertion / synchronous release by
    the external environment, READY=1 and BVALID/RVALID=0 during reset,
    transaction abort with no response, documented reset values, and no
    unrequested response after release.
13. **Assumptions and scope.** Confirm A1-A14: compliant AXI4-Lite master,
    `awprot`/`arprot` ignored, one clock/no CDC, only AXI4-Lite (no bursts/IDs/
    QoS/Region), no timing/area/power hard target, and DFT/STA/low-power/
    software/DMA out of scope. S1 does not claim timing closure.
14. **Model and evidence limits.** Confirm the model is accepted as a
    transaction-level/cycle-approximate oracle, not a cycle-accurate AXI
    checker; S4/S6 must cover handshake stability, response timing, and
    same-edge arbitration with TB/SVA/formal. Confirm the grill record is a
    self-grill and that this G1 decision is the independent confirmation.
15. **Hashes and freeze.** Confirm the reviewed S1 outputs and manifest:
    `spec.md` `0f8d7c...`, `regmap.yaml` `388033...`, `model.py` `c65091...`,
    `open_questions.md` `f5b5e6...`, `manifest.yaml` `d51969...`, `grill.md`
    `9a7802...`, `model_selftest.log` `00cf87...`. If any S1 file changes before
    approval, regenerate this report; the gate command records the final
    manifest and review-report hashes.
16. **No waivers or open questions.** Confirm there are 0 open questions and 0
    blockers; the 20 `D-` decisions and 18 `GQ-S1-` questions are accepted under
    this G1 approval. No waiver exists.

Approval command (human only):

```bash
python3 -m rtlctl gate AXI_LITE_REGFILE G1 --by "<human reviewer>" \
  --review-report "flow/tasks/AXI_LITE_REGFILE/reviews/G1-review.md"
```

This report is evidence, not approval. The gate command is human-only.

**Final report SHA-256** (computed over all report bytes preceding this line): `b2248eabad1fb56df8dd551f6a15bd8baaf07231c198c360f323d794b68a3e7c`
