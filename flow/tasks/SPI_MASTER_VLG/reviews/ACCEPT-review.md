# ACCEPT review report: SPI_MASTER_VLG

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Gate | `ACCEPT` |
| Stage | `S8_signoff` |
| Generated | `2026-12-10T12:28:39+00:00` |
| Reviewer | `gate-reviewer` (automated evidence check) |
| Recommendation | **PASS** |
| Report path | `flow/tasks/SPI_MASTER_VLG/reviews/ACCEPT-review.md` |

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
| evidence paths present | PASS | 18 path(s) checked |

## Open questions and waivers

None unresolved.

## Blockers

None open.

## Evidence files

| Evidence | Exists |
|---|---|
| `evidence/lint.log` | yes |
| `evidence/synth.log` | yes |
| `evidence/synth_strict_v2001.log` | yes |
| `evidence/formal_rerun.log` | yes |
| `evidence/model_selftest.log` | yes |
| `evidence/sim_smoke/smoke.log` | yes |
| `evidence/sim_full/full.log` | yes |
| `evidence/coverage/coverage_line_toggle.txt` | yes |
| `evidence/coverage/coverage/coverage.log` | yes |
| `evidence/equivalence_compare.log` | yes |
| `evidence/harness_verify_copies.log` | yes |
| `evidence/icarus_smoke.log` | yes |
| `evidence/icarus_g2001_compile.log` | yes |
| `evidence/hash_audit_post.log` | yes |
| `evidence/traceability_audit.log` | yes |
| `evidence/build_delivery.log` | yes |
| `evidence/deliver_smoke.log` | yes |
| `../../../../deliver/SPI_MASTER_VLG` | yes |

## Human approval

```bash
python -m rtlctl gate SPI_MASTER_VLG ACCEPT --by "<reviewer>" --review-report "flow/tasks/SPI_MASTER_VLG/reviews/ACCEPT-review.md"
```

This report is evidence, not approval. The gate command is human-only.

---

## Independent reviewer findings

Reviewer: independent gate reviewer (this session). The review was read-only for
all stage artifacts. No `rtlctl gate` command was run; ACCEPT remains pending.

### 1. Commands executed and results

| Command | Result |
|---|---|
| `python3 -m rtlctl review SPI_MASTER_VLG ACCEPT` | PASS. First run at `2026-12-10T12:19:33+00:00`; S8 documentation was updated at `12:19:57`; final run at `2026-12-10T12:28:39+00:00` after the update, still PASS. |
| `python3 -m rtlctl validate SPI_MASTER_VLG` | `SPI_MASTER_VLG: contract valid` (run twice, including after the S8 update). |
| `python3 -m rtlctl status SPI_MASTER_VLG` | S0-S7 `approved`, S8 `ready_for_review`, all stages `q=0 b=0`; G1/G2/G3 approved, ACCEPT pending. |
| `python3 -m rtlctl lint SPI_MASTER_VLG` | `status: pass (exit 0)`; Verilator 5.055, no error/warning lines. |
| `python3 -m rtlctl synth SPI_MASTER_VLG --top spi_master_top` | `status: pass (exit 0)`; `check` reports `0 problems`; 1712 cells, 385 FF (337 `$_DFFE_PN0P_` + 45 `$_DFF_PN0_` + 3 `$_DFF_PN1_`); 1 unique warning (2 total) for the planned FIFO memory-to-registers mapping. |
| `python3 -m rtlctl formal SPI_MASTER_VLG` | 24/24 sby configs pass; no fail/rc!=0 line in the complete captured output. |
| `python3 -m unittest discover -s flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence -p 'audit_hashes_test.py' -v` | 156/156 hashed S0-S7 outputs pass, 0 fail, 0 missing; G1/G2/G3 manifest and review hashes MATCH; `SPI_MASTER` ACCEPT manifest and review hashes MATCH. Re-run after my formal rerun, still clean. |
| Independent S0-S8 hash audit (reviewer-owned, read-only; removed after run) | 163 declared outputs checked: 159 hashed outputs MATCH, 0 fail, 0 missing, 4 directory entries. S8: 3/3 file hashes MATCH; 17/17 S8 input hashes MATCH. |
| `sha256sum -c SHA256SUMS` in `deliver/SPI_MASTER_VLG/` | 41/41 files OK. |
| S8 traceability audit log cross-check | 48/48 F mapped, 39/39 VF must-pass, 67/67 VS referenced, 38/38 directed test names present, 0 failures. |
| Raw-log cross-check | smoke 70/70; directed 38/38; random 600/600; combined 638/638; functional 217/217; cross 102/104 + 2 CX-004; line 99.0% (103/104), toggle 92.1% (1601/1738); equivalence comparator `RESULT: PASS`; Icarus directed 1/1 PASS; delivery smoke 70/70. |

The strict Icarus `-g2001` compile was not independently re-run because the
reviewer command allowlist does not include direct `iverilog` invocation. I
cross-checked the recorded log instead: it is empty and exit 0, and the S5
`icarus.log` (hash-verified in the S5 manifest) records the same result.

### 2. Hash audit

| Stage | Checked | Hashed MATCH | Fail | Missing | Directory entries |
|---|---:|---:|---:|---:|---:|
| S0_intake | 1 | 1 | 0 | 0 | 0 |
| S1_spec | 5 | 5 | 0 | 0 | 0 |
| S2_arch | 3 | 3 | 0 | 0 | 0 |
| S3_microarch | 5 | 5 | 0 | 0 | 0 |
| S4_vplan | 5 | 5 | 0 | 0 | 0 |
| S5_rtl | 11 | 10 | 0 | 0 | 1 (`rtl/core`) |
| S6_tb | 125 | 124 | 0 | 0 | 1 (`tb`) |
| S7_debug | 4 | 3 | 0 | 0 | 1 (`patches`) |
| S8_signoff | 4 | 3 | 0 | 0 | 1 (`evidence`) |
| **Total** | **163** | **159** | **0** | **0** | **4** |

Gate/review hashes independently recomputed:

- VLG G1: manifest `9f891ac7…4a67a9c` MATCH; review `ed7de8e4…81c665dd` MATCH.
- VLG G2: manifest `a25b268e…c342cb3c17` MATCH; review `55440047…259960a98` MATCH.
- VLG G3: manifest `dfae2895…9b9c07da9` MATCH; review `ecda1545…d9cab8bc` MATCH.
- `SPI_MASTER` ACCEPT: manifest `69dd6ac2…80cab80` MATCH; review `8633de40…1bc677` MATCH; status `approved` by `SPI reviewer`.

Reviewed S8 revision (current, after the `12:19:57` documentation update):

| File | SHA-256 |
|---|---|
| `S8_signoff/manifest.yaml` | `b33699b08298fd90683527259b176a340c670aa2061b7fd29d6c13a83782da17` |
| `S8_signoff/signoff.md` | `1af4e7c606ed90a7df566e99f8d5af7bdb3b35785b3741bcd61980fa93cfa7c7` |
| `S8_signoff/evidence.md` | `61e01edc126f558d0e743ff02f46d77db3e8ba447733dc9c3ad6f7bd9d735da9` |
| `S8_signoff/tool_report.md` | `388183d6fa55b0015d65a1b1dc2d0af7ebb4bbe94ab972b7e627bdb21d257071` |

Inheritance legitimacy: all 14 reused S1-S4 files (`spec.md`, `regmap.yaml`,
`model.py`, `open_questions.md`, `architecture.md`, `decision.md`,
`microarch.md`, `fsm.md`, `timing.md`, `coding_plan.md`, `vplan.yaml`,
`coverage.yaml`, `formal.yaml`, `signoff.yaml`) are byte-identical to their
`SPI_MASTER` sources. There is no VLG interface, register-map, microarchitecture,
or vplan content change. VLG G1/G2/G3 are reuse approvals issued after the
`SPI_MASTER` ACCEPT dependency, with distinct approver and stage owners. The
referenced `SPI_MASTER` G1/G2/G3 manifest hashes `af9ab466…`, `70212012…`, and
`ffdae8fc…` match the current `SPI_MASTER` S1/S3/S4 manifests; the dependency
ACCEPT predates the VLG reuse gates.

### 3. Traceability spot-check (independent read of spec, vplan, and tests)

| F | Spec intent checked | VF | VLG evidence read | Finding |
|---|---|---|---|---|
| F-013 | SCLK half-period `(DIV+1)` PCLK, DIV=0 = PCLK/2 | VF-012 | `test_vs017_vs018_divider_and_frame_timing` asserts `setup_cycles == div+1`, all edge intervals, hold, 16 edges, DIV 0/1/3/15/255, and DIV=65535 first two edges; FP-003 bounded | PASS |
| F-023 | BUSY=1 in ACTIVE/CS_HOLD, 0 idle | VF-022 | `test_vs038_vs039_cs_hold_busy` reads STATUS during CS_HOLD and idle, checks the `busy` probe at DIV=0, and holds CS low; FP-015 bounded | PASS |
| F-030 | Push if not full; discard + RX_OVF + TX_DONE if full | VF-028 | `test_vs045…fifo_matrix` fills RX to 16 and checks the 17th completion sets RX_OVF and TX_DONE; `test_vs010…` covers same-cycle read | PASS |
| F-040 | `spi_irq = \|(INT_STATUS & INT_EN)`, masked source low | VF-037 | `test_vs058_vs061…` checks IRQ low before completion and high after; `test_random_irq_equation`; FP-013 | PASS |
| F-041 | No threshold reassert after clear while condition true | VF-032 | `test_vs055…` clears TX_THRESH while true, waits 4 cycles, checks no reassert, then re-arms after false; FP-009 | PASS |
| F-042 | No start/CS when disabled or reset; exactly one CS | VF-038 | `test_vs016…` holds CS high 10-20 frame times while disabled and after reset; structural test checks exactly one `spi_cs_n`; FP-001/FP-014 | PASS |
| F-043 | SCLK <= PCLK/2 and 8-bit frames | VF-012 | DIV=0 measured with 1-PCLK edge interval and 16 edges; FP-002 | PASS |
| F-044 | No unread-byte overwrite without RX_OVF; no full push; no empty pop | VF-039 | FIFO matrix, W1C/overflow, and simultaneous push/pop tests; FP-005/FP-006/FP-018 | PASS |
| F-045 | Masked source no IRQ; read does not clear/change flags | VF-036 | `test_vs060_vs063_int_en_masking` per-source mask matrix, flag remains visible when masked | PASS |
| F-046 | No side effects on invalid/reserved/unaligned/RO/WO access | VF-006 | `test_vs001…apb_matrix` snapshots all registers before/after invalid writes; FP-016 | PASS |
| F-047 | APB read does not perturb SPI/FIFO/flags except RX_DATA pop | VF-007 | `test_random_apb_reads_active` compares the monitored waveform summary with and without reads; `test_vs010…` | PASS |
| F-048 | Only PCLK; no CDC | VF-011 | `test_vs023_vs044…` scans the selected five `.v` files for clock/reset events and one CS; lint/synth single-clock result | PASS |

No must-pass feature is waived wholesale. All 39 VF rows are `must_pass: true`;
the only waivers are the three inherited special-case/coverage waivers and the
two logically-impossible CX-004 bins.

### 4. Gap disposition

| ID | Finding | Class | Disposition / human action |
|---|---|---|---|
| REV-01 | S8 `signoff.md`/`evidence.md` and the S8 manifest hashes were updated at `12:19:57`, after the first canonical review at `12:19:33`; the final review was rerun at `12:28:39`. The change is documentation-only (GAP-EQ-01 disclosure) and the current S8 hashes match. | Process | Human should confirm the reviewed revision (`manifest.yaml` `b33699…`) and ensure no further S8 edit occurs before approval; if it does, regenerate this report. |
| GAP-DOC-01 | 74 of 87 inherited vplan evidence strings name `SPI_MASTER` per-scenario logs that do not exist on disk. | Documentation | Accepted as vplan doc drift at `SPI_MASTER` ACCEPT; the S8 index maps each VF to the concrete VLG test. Accept, or have verif-planner refresh in a new G3-reviewed revision. |
| GAP-DOC-02 | 12 inherited `assertions_*.log` names are not materialized. | Documentation | cocotb assertions/monitor checks and formal cover the invariants; no assertion failures observed. Accept or require a TB/verif-planner artifact refresh. |
| GAP-WAIVER-01 | The inherited waiver records have no explicit `expiry` field. | Metadata | Human must set/confirm expiry and revalidate W-001, W-COV-001, W-COV-002, and CX-004 x2 at ACCEPT. Not a verification hole. |
| GAP-FORMAL-01 | FP-003, FP-015, FP-019 are bounded `bmc` (40/72, 24, 20/40), not unbounded induction; formal covers DIV=0/1 only. | Evidence limit | Human must explicitly re-accept the bounded results; DIV=2..65535 relies on simulation VS-017/VS-018 and the full DIV=65535 frame. |
| GAP-EQ-01 | No simultaneous SV+VLG VCD/FST diff and no lockstep cycle trace; `task.yaml` DoD wording says "waveform comparison". | DoD interpretation | Human must accept the documented matched-basis comparison (tests/seeds/coverage/formal/synthesis) or request a separate cross-DUT waveform/lockstep run. |
| OBS-01 | `rtlctl synth` passes `-sv` to `read_verilog`. | Tool | Strict no-`-sv` Yosys run and Icarus `-g2001` compile are separate evidence; accept. |
| OBS-02 | cocotb's Icarus makefile forces `-g2012`. | Tool | Icarus is compatibility-only; strict `-g2001` compile is separate. Verilator remains the signoff simulator. |
| OBS-03 | Coverage summary is emitted by the directed suite; the 120 random seeds are not aggregated. | Provenance | Directed suite alone closes 217/217 and 102/104 + 2 waivers; closure does not depend on aggregation. |
| OBS-05 | `coverage_line_toggle.txt` title still says `# SPI_MASTER line/toggle coverage` and comments list `.sv` names. | Cosmetic | Confirmed. The report data is from the VLG build: the command line names the five `SPI_MASTER_VLG/S5_rtl/rtl/core/*.v` files and the S8 coverage run path. Fix in a later doc cleanup; no data impact. |

### 5. Reviewer notes

- The first deterministic review was generated before the S8 documentation
  update. I did not edit S8; I re-ran `rtlctl review` after the update so the
  canonical section and the recommendation above refer to the current S8
  manifest. The S8 `hash_audit_post.log` covers S0-S7 only and cannot detect an
  S8 documentation edit; the S8 output hashes therefore had to be checked
  directly (done here).
- There is no `hash_audit_final.log`. The manifest-referenced post-rerun audit is
  `S8_signoff/evidence/hash_audit_post.log`; it exists, matches its recorded
  hash, and reproduces the 156/156 S0-S7 result.
- The copied `S4_vplan/signoff.yaml` still carries `block: SPI_MASTER`,
  `status: ready_for_review`, `gate: G3` and `SPI_MASTER` evidence paths; this
  is the frozen provenance copy acknowledged as GAP-DOC-01/02. The VLG S4
  manifest and `gates.yaml` are the authoritative VLG records.
- `Q-VLG-1` in S0 is `resolved` and `rtlctl status` shows `q=0`, but the
  resolution text says "Human selected…" without a named `resolved_by`; the
  resolved B1 text still says Q-VLG-1 "remains open". This is stale wording,
  not an open question.
- No test, assertion, coverpoint, seed, formal depth, or hard gate was weakened
  for VLG. The only `test_spi_full.py` changes are the VS-023/VS-044 structural
  source selection and stricter reset checks; the only `sim/Makefile` changes
  are DUT profile plumbing and per-DUT build directories. The formal harness
  contains no `assume` statement.

### 6. Top three risks

1. **Equivalence basis narrower than the task DoD wording (GAP-EQ-01).** A
   divergence that is invisible to the shared scoreboard, monitor, coverage,
   formal set, and synthesis profile could escape because no simultaneous
   SV/VLG waveform or lockstep trace exists.
2. **Bounded formal and DIV abstraction (GAP-FORMAL-01).** FP-003/FP-015/FP-019
   are `bmc` at 40/72, 24, and 20/40; formal covers DIV=0/1 only. Large-DIV
   behavior rests on simulation, including the full DIV=65535 frame.
3. **Maintenance/metadata risk.** The TB is a one-time copy (future
   `SPI_MASTER` TB fixes do not propagate automatically), the waiver records
   lack expiry, and the vplan evidence paths still name `SPI_MASTER`. None is a
   current functional failure, but each needs an owner decision.

### 7. Recommendation

**PASS.** The deterministic checks, independent hash audit, raw logs, and
traceability spot-check support ACCEPT. The findings are documentation,
metadata, and explicit evidence-limit items, not verification failures. If the
human interprets the `task.yaml` DoD as requiring a simultaneous SV/VLG
waveform comparison, treat ACCEPT as deferred and request that run before
approval; otherwise accept the documented matched-basis evidence.

## Conditions for human approval

The human approver must explicitly decide all of the following; none is implied
by this report:

1. **Inherited gates.** Accept the VLG G1/G2/G3 reuse approvals issued by
   `SPI reviewer` on `2026-12-10`, based on the byte-identical `SPI_MASTER`
   S1-S4 artifacts and the approved `SPI_MASTER` ACCEPT dependency.
2. **Bounded formal re-accept.** Re-accept FP-003 (`bmc` 40/72), FP-015
   (`bmc` 24), and FP-019 (`bmc` 20/40), and accept that formal covers DIV=0/1
   while DIV=2..65535 is simulation evidence.
3. **Equivalence basis (GAP-EQ-01).** Accept the matched-basis SV-vs-VLG
   comparison (same tests, seeds, scoreboard, coverage, formal set, and 385 FF /
   1712 cell profile) with no side-by-side VCD/FST diff or lockstep trace, or
   request the separate cross-DUT waveform/lockstep run before approval. This
   is the one item where the `task.yaml` DoD wording ("waveform comparison") is
   broader than the evidence actually collected.
4. **Copied TB drift (R-VLG-01).** Accept that the VLG TB is a one-time copy of
   the frozen `SPI_MASTER` TB, with only the expected Makefile and
   structural-test source-selection changes; future `SPI_MASTER` TB fixes need
   explicit TB-owner propagation.
5. **Waiver expiry and revalidation (GAP-WAIVER-01).** Confirm or set the expiry
   for W-001, W-COV-001, W-COV-002, and the two CX-004 waivers, and confirm they
   remain approved. No must-pass VF/F is waived wholesale.
6. **Icarus caveat.** Accept that the cocotb Icarus smoke uses `-g2012`, that
   the strict `-g2001` compile is separate evidence (empty log, exit 0), and
   that Verilator remains the signoff simulator.
7. **Coverage report title (OBS-05).** Accept that the VLG coverage report title
   and comments still say `SPI_MASTER` and list `.sv` file names, while the
   measured data is from the five VLG `.v` files; or request a cosmetic
   regeneration.
8. **Reviewed revision.** Confirm the S8 manifest
   `b33699b08298fd90683527259b176a340c670aa2061b7fd29d6c13a83782da17` and the
   S8 document hashes listed in section 2 above, and confirm no S8 edit occurs
   after `2026-12-10T12:19:57+00:00` (the final review was generated at
   `12:28:39`). If S8 changes again, regenerate this report before gating.
9. **Documentation drift.** Accept GAP-DOC-01/02 (inherited vplan evidence path
   names and `assertions_*.log` names not materialized; the S8 index maps the
   concrete VLG tests), or have the S4 verif-planner/TB owner refresh those
   documents in a separately reviewed revision.

With those decisions recorded, the human may run the approval command shown in
the canonical section, using this report. This report is evidence, not approval;
the gate remains human-only.
