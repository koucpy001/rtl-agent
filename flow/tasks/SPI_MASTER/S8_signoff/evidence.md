# Evidence index: SPI_MASTER S8 signoff

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S8_signoff` |
| Owner | `signoff-auditor` |
| Audit date | `2026-12-10` |
| Gate | `ACCEPT` (pending, human-only) |
| Verdict | **PASS** for the S8 evidence audit; ACCEPT remains a human decision |
| S8 evidence root | `flow/tasks/SPI_MASTER/S8_signoff/evidence/` |

This file is the evidence index for the SPI_MASTER ACCEPT review. Every claim
below has a command, a seed, or a file path behind it. The S8 re-runs were
written only under `S8_signoff/evidence/`; no S6/S7 hashed artifact was
modified (see `#hash-audit`).

Path abbreviations used in tables:

- `S8-FD` = `flow/tasks/SPI_MASTER/S8_signoff/evidence/sim_full/full_directed.log`
- `S8-FL` = `flow/tasks/SPI_MASTER/S8_signoff/evidence/sim_full/full.log`
- `S8-SM` = `flow/tasks/SPI_MASTER/S8_signoff/evidence/sim_smoke/smoke.log`
- `S8-FR` = `flow/tasks/SPI_MASTER/S8_signoff/evidence/formal_rerun.log`
- `S8-CV` = `flow/tasks/SPI_MASTER/S8_signoff/evidence/coverage/coverage_line_toggle.txt`
- `S8-LINT` = `flow/tasks/SPI_MASTER/S8_signoff/evidence/lint.log`
- `S8-SYN` = `flow/tasks/SPI_MASTER/S8_signoff/evidence/synth.log`
- `S6-FD` = `flow/tasks/SPI_MASTER/S6_tb/sim/results/full_directed.log`
- `S6-AL` = `flow/tasks/SPI_MASTER/S6_tb/sim/results/assertions.log`
- `FP` = `flow/tasks/SPI_MASTER/S6_tb/formal/FP-xxx.log`
- `TR` = `flow/tasks/SPI_MASTER/S8_signoff/tool_report.md`

---

## 0. Verdict summary

- Gate order: G1 -> G2 -> G3 approved in order; ACCEPT pending. No stage
  blocker and no unresolved S0-S7 question. **PASS**.
- Hash audit: 143/143 hashed outputs across S0-S7 match their manifests after
  all S8 re-runs. Gate manifest/review hashes match. **PASS**.
- Regression: smoke 70/70, full directed 38/38, full seeds 600/600, combined
  638/638; 0 fail, 0 timeout, 0 skip. **PASS**.
- Static: lint 0 errors and 0 warnings; synthesis `check` 0 problems; no latch,
  multi-driver, undriven net, or combinational loop. **PASS**.
- Formal: 24/24 sby runs pass, covering all 19 must-pass properties. FP-003,
  FP-015, FP-019 are bounded `bmc`; the rest closed by k-induction. **PASS**
  with the documented FP-015 fallback note.
- Coverage: functional 217/217; cross 102/104 hits + 2 approved CX-004 waivers
  = 104/104 accounting; line 99.0% (103/104); toggle 92.1% (1601/1738).
  **PASS**. The single uncovered line is the unreachable illegal-state default
  branch; the line gate is met (no line waiver required), and W-COV-002 only
  nominally covers it if synthesis optimizes the branch (it did not).
- Waivers: W-001, W-COV-001, W-COV-002, and the two CX-004 bins have recorded
  human approval and rationale; no must-pass VF/F is waived wholesale.
  **PASS** with the expiry-metadata observation below.
- Icarus: attempted; compile reached `vvp` but the cocotb/Icarus Python
  embedding failed. **NOT RUN**; Verilator remains the signoff simulator
  (R-009). This is reported as a tool-flow limitation, not a pass.
- Documentation gaps: GAP-DOC-01/02 (vplan per-scenario/per-domain log names not
  materialized; S8 evidence index supplies the concrete paths), GAP-WAIVER-01
  (expiry field absent in waiver records), GAP-FORMAL-01 (FP-015 bmc is a
  plan-sanctioned post-G3 fallback). See section 15.

---

<a id="gate-history"></a>
## 1. Gate history and approval records

Exact `gates.yaml` fields:

| Gate | status | approved_by | approved_at | note | manifest_sha256 | review_report | review_sha256 |
|---|---|---|---|---|---|---|---|
| G1 | approved | `G1-reviewer` | `2026-12-09T07:25:42+00:00` | `SPI_MASTER-G1-20261209-01:SPI_MASTER G1 spec-freeze review; approved_by spelling corrected Gl-reviewer -> G1-reviewer on 2026-12-10 (metadata only, approval unchanged; manifest_sha256 refreshed to the corrected S1 manifest)` | `af9ab466f5d30b3c5d6af7234f4094bc2bd65c898879f99c231be97ad18068a1` | null | null |
| G2 | approved | `G2-reviewer` | `2026-12-09T09:21:02+00:00` | `SPI_MASTER-G2-20261209-01: microarchitecture review accepted` | `70212012ab2a7984c2db27df3afd0fc699dba784aaef344b78d80209911a4256` | null | null |
| G3 | approved | `G3 reviewer` | `2026-12-09T12:47:29+00:00` | `SPI_MASTER-G3-20261209-01:verification plan accepted` | `ffdae8fc31a1fd53fdfb5d5335587ecce688cdfa2a26ba9f67fc0f31365511b6` | `flow/tasks/SPI_MASTER/reviews/G3-review.md` | `1eee1454f96790d4c0691b15cf9aa0974dd9e6e4a737894b25a50def573a660f` |
| ACCEPT | pending | null | null | null | null | null | null |

Observations:

- The order is strict: G1 (07:25) -> G2 (09:21) -> G3 (12:47), all before the
  S8 audit. ACCEPT is still pending; the agent did not run `rtlctl gate`.
- No gate is self-approved: the G1/G2/G3 approver strings are distinct from the
  stage owners (`spec-modeler`, `microarchitect`, `verif-planner`).
- The G1 `approved_by` spelling was corrected on 2026-12-10 from `Gl-reviewer`
  to `G1-reviewer`; the correction is metadata-only and the approval is
  unchanged. The G1 `manifest_sha256` was refreshed to
  `af9ab466f5d30b3c5d6af7234f4094bc2bd65c898879f99c231be97ad18068a1`, which is
  the hash of the current corrected `S1_spec/manifest.yaml`. Gate order is
  unaffected.
- G1/G2 do not record `review_report`/`review_sha256`; only G3 does. The task
  brief and the G3 gate record require the G3 review report; this is an
  observation, not a gate-order failure.
- G3 review hash recomputed and matches `1eee1454...`. The G3 review
  recommendation is **PASS**.
- S0-S7 manifests: all `status: approved`; `blockers: []`; every open question
  is `resolved` or `waived` with a `waived_by`/`resolved_by`. `rtlctl status`
  reports 0 open questions and 0 blockers for every stage.

---

<a id="hash-audit"></a>
## 2. Manifest and gate hash audit

Command (S8 wrapper; shell policy allows `python3 -m unittest`, not an arbitrary
script path):

```bash
python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
  -p 'audit_hashes_test.py' -v
```

Logs:

- `flow/tasks/SPI_MASTER/S8_signoff/evidence/hash_audit.log` (before re-runs)
- `flow/tasks/SPI_MASTER/S8_signoff/evidence/hash_audit_post.log` (after all re-runs)

Result: both runs are identical; **143/143** hashed file outputs match the S0-S7
manifests; **0 fail, 0 missing**.

| Stage | hashed outputs checked | pass | fail | missing | directory/no-hash entries |
|---|---:|---:|---:|---:|---:|
| S0_intake | 1 | 1 | 0 | 0 | 0 |
| S1_spec | 4 | 4 | 0 | 0 | 0 |
| S2_arch | 4 | 4 | 0 | 0 | 0 |
| S3_microarch | 5 | 5 | 0 | 0 | 0 |
| S4_vplan | 5 | 5 | 0 | 0 | 0 |
| S5_rtl | 5 | 5 | 0 | 0 | 1 (`rtl/core/`) |
| S6_tb | 116 | 116 | 0 | 0 | 2 (`tb/`, `sim/results/coverage/annotated/`) |
| S7_debug | 3 | 3 | 0 | 0 | 1 (`patches/`) |
| **Total** | **143** | **143** | **0** | **0** | **4** |

Gate hash audit (current recomputation; `hash_audit_post.log` is the historical
pre-correction run):

| Gate | recorded manifest_sha256 | current manifest_sha256 | result |
|---|---|---|---|
| G1 | `af9ab466...18068a1` | `af9ab466...18068a1` | MATCH |
| G2 | `702120...1a4256` | `702120...1a4256` | MATCH |
| G3 | `ffdae8...5511b6` | `ffdae8...5511b6` | MATCH |
| G3 review | `1eee14...a660f` | `1eee14...a660f` | MATCH |

G1's recorded `manifest_sha256` equals the current
`S1_spec/manifest.yaml` hash
`af9ab466f5d30b3c5d6af7234f4094bc2bd65c898879f99c231be97ad18068a1`; G2/G3 and
the G3 review also match. `hash_audit_post.log` was captured before the
2026-12-10 G1 metadata correction, so its G1 line records the then-current S1
manifest hash `6b5e3c...d897aec`. The four S1 output files (`spec.md`,
`regmap.yaml`, `model.py`, `open_questions.md`) did not change, so the 143/143
output audit still holds. Other stages' manifests record `../gates.yaml` input
snapshots from their own approval times; those snapshots are historical, because
`gates.yaml` legitimately changes on later approvals. The S8 manifest's own
`../gates.yaml` input snapshot is refreshed to the current file.

Critical source hashes recomputed directly:

| Item | SHA-256 |
|---|---|
| `S5_rtl/rtl/core/spi_master_top.sv` | `df0a3b5c77b92f1f91314faf6927245b203f5018e476b697f6307f6dc6ba83a1` |
| `S5_rtl/rtl/core/spi_apb_regs.sv` | `92ce0da991ed811b83ad292de73a3848541953ea52fc04c10fd9330a9ac55899` |
| `S5_rtl/rtl/core/spi_fifo.sv` | `269c944baccb664cf3c6d252c7a9663a7b7470e4677a40675949911fdc08a93d` |
| `S5_rtl/rtl/core/spi_engine.sv` | `cc94d540d432a57ff3617ac2bbaa2003d1b72cf28799ccf3aaeef3c323802f6e` |
| `S5_rtl/rtl/core/spi_reset_sync.sv` | `83ccd6472853551edca2da7f3d1f981b2da2119ffbb492dab0b91e7b9bcbfbe1` |
| `S4_vplan/vplan.yaml` | `3dbf2d3ee8f595f2b68bd05269570a2458d2c59858000f00ac7231017445224d` |
| `S4_vplan/coverage.yaml` | `9dcafb3ec25db9cc8ca887575eefa32d1adb1da73bee6d7319e3a0f43565b596` |
| `S4_vplan/formal.yaml` | `42acba309dde157bd0365ad405f8b6908c950a5bad01ea21dfa41e493b8c467b` |
| `S4_vplan/signoff.yaml` | `80f8874c5caa0e3867c862a3f62c5e5a712bbbdceb22e2b749c9a4a7556ae22c` |

The post-rerun audit is the proof that the S8 simulation/coverage/formal re-runs
did not modify S6/S7 hashed artifacts. The formal re-run regenerated only the
`sby` work directories, not the hashed `FP-*.log` files or
`formal_summary.log`.

---

<a id="traceability"></a>
## 3. Requirement -> verification feature matrix (F-001..F-048)

Every requirement maps to at least one `VF-xxx`; every `VF-xxx` is must-pass and
has at least one scenario and a concrete evidence path. The evidence column
names the actual S8/S6 artifact; the detailed command/seed/owner/date is in the
VF index (section 4). `F` rows without a formal entry are simulation/directed
unless the VF row says otherwise.

| F | VF | Scenario(s) | Concrete evidence (path + test/formal) | Result |
|---|---|---|---|---|
| F-001 | VF-001 | VS-001, VS-002, VS-011 | `S8-FD`: `test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix`; `S6-AL` | PASS |
| F-002 | VF-001 | VS-001, VS-002, VS-011 | `S8-FD` APB matrix; `FP-011` | PASS |
| F-003 | VF-001 | VS-001, VS-002, VS-011 | `S8-FD` APB matrix; `FP-011` | PASS |
| F-004 | VF-002 | VS-003 | `S8-FD` APB matrix (VS-003); `FP-016` | PASS |
| F-005 | VF-003 | VS-004 | `S8-FD` APB matrix (VS-004) | PASS |
| F-006 | VF-005 | VS-006, VS-007, VS-066 | `S8-FD`: `test_vs006_side_effect_only_in_access_phase`, `test_random_apb_traffic`, `test_vs064_vs065_vs066_boundary_writes`; `FP-011` | PASS |
| F-007 | VF-004 | VS-005 | `S8-FD` APB matrix (VS-005) | PASS |
| F-008 | VF-008 | VS-001, VS-012, VS-013 | `S8-FD`: `test_vs012_vs013_reset_values_and_release`; `FP-017` | PASS |
| F-009 | VF-008 | VS-012, VS-013 | `S8-FD` reset test; `FP-017` | PASS |
| F-010 | VF-009 | VS-014, VS-015 | `S8-FD`: `test_vs014_vs015_reset_during_frame_and_hold`; `FP-010` | PASS |
| F-011 | VF-010 | VS-016 | `S8-FD`: `test_vs016_vs043_vs051_start_gating_and_preload`; `FP-014` | PASS |
| F-012 | VF-011 | VS-023 | `S8-FD`: `test_vs023_vs044_single_clock_one_cs_analysis`; `TR#single-clock` | PASS |
| F-013 | VF-012 | VS-017, VS-018, VS-065 | `S8-FD`: `test_vs017_vs018_divider_and_frame_timing`, `test_vs064_vs065_vs066_boundary_writes`; `FP-002`, `FP-003` (bounded) | PASS |
| F-014 | VF-013 | VS-019 | `S8-FD`: `test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes`; `FP-015` (bounded) | PASS |
| F-015 | VF-014 | VS-020, VS-021, VS-022, VS-064, VS-065 | `S8-FD`: modes test, `test_vs021_midframe_config_latch`, `test_random_config_latch`, `test_vs064_vs065_vs066_boundary_writes`; `FP-012` | PASS |
| F-016 | VF-015 | VS-024, VS-025 | `S8-FD` modes test; `FP-002` | PASS |
| F-017 | VF-016 | VS-026 | `S8-FD`: `test_vs026_vs030_vs031_vs032_external_miso_and_loopback` | PASS |
| F-018 | VF-017 | VS-027, VS-028 | `S8-FD` modes test | PASS |
| F-019 | VF-018 | VS-029 | `S8-FD` modes test; `FP-019` (bounded) | PASS |
| F-020 | VF-019 | VS-030, VS-031, VS-067 | `S8-FD`: external-MISO test, `test_vs067_apb_read_backpressure` | PASS |
| F-021 | VF-020 | VS-032, VS-033 | `S8-FD`: external-MISO test, `test_vs033_loopback_selection_latched` | PASS |
| F-022 | VF-021 | VS-034..VS-038, VS-067 | `S8-FD`: `test_vs034_vs035_vs036_vs037_cs_bursts`, `test_vs037_empty_fifo_boundary_push`, `test_vs038_vs039_cs_hold_busy`, `test_vs067_apb_read_backpressure`; `FP-003` (bounded), `FP-004` | PASS |
| F-023 | VF-022 | VS-039 | `S8-FD`: `test_vs038_vs039_cs_hold_busy`; `FP-015` (bounded) | PASS |
| F-024 | VF-023 | VS-040, VS-041, VS-064 | `S8-FD`: `test_vs040_vs041_vs042_vs050_disable_and_retention`, `test_vs064_vs065_vs066_boundary_writes` | PASS |
| F-025 | VF-024 | VS-035, VS-042 | `S8-FD`: CS bursts test, disable/retention test | PASS |
| F-026 | VF-014 | VS-021, VS-022, VS-033 | `S8-FD`: mid-frame latch, random config, loopback latch | PASS |
| F-027 | VF-025 | VS-045 | `S8-FD`: `test_vs045_vs046_vs047_vs048_vs049_fifo_matrix`; `TR#fifo-depth` | PASS |
| F-028 | VF-026 | VS-046 | `S8-FD` FIFO matrix (VS-046); `FP-005` | PASS |
| F-029 | VF-027 | VS-047 | `S8-FD` FIFO matrix (VS-047) | PASS |
| F-030 | VF-028 | VS-048, VS-010 | `S8-FD`: FIFO matrix, `test_vs010_rx_read_at_completion_full`; `FP-007` | PASS |
| F-031 | VF-029 | VS-049 | `S8-FD` FIFO matrix (VS-049); `FP-006` | PASS |
| F-032 | VF-030 | VS-050, VS-051 | `S8-FD`: disable/retention, start-gating/preload | PASS |
| F-033 | VF-030 | VS-051 | `S8-FD`: start-gating/preload | PASS |
| F-034 | VF-031 | VS-053, VS-054, VS-066 | `S8-FD`: `test_vs053_vs059_w1c_and_overflow`, `test_vs064_vs065_vs066_boundary_writes`; `FP-008` | PASS |
| F-035 | VF-032 | VS-055, VS-056, VS-057 | `S8-FD`: `test_vs055_vs056_vs057_threshold_edges`; `FP-009` | PASS |
| F-036 | VF-033 | VS-058 | `S8-FD`: `test_vs058_vs061_tx_done_timing_and_irq`; `FP-007` | PASS |
| F-037 | VF-034 | VS-059 | `S8-FD`: `test_vs053_vs059_w1c_and_overflow`; `FP-007` | PASS |
| F-038 | VF-031, VF-035 | VS-053, VS-054, VS-061 | `S8-FD`: W1C/overflow, boundary writes, TX_DONE/IRQ; `FP-008` | PASS |
| F-039 | VF-036 | VS-060, VS-063 | `S8-FD`: `test_vs060_vs063_int_en_masking` | PASS |
| F-040 | VF-037 | VS-061, VS-062 | `S8-FD`: TX_DONE/IRQ, `test_random_irq_equation`; `FP-013` | PASS |
| F-041 | VF-032 | VS-055, VS-057 | `S8-FD`: threshold edges; `FP-009` | PASS |
| F-042 | VF-038 | VS-043, VS-044 | `S8-FD`: start-gating/preload, single-clock/one-CS analysis; `TR#one-cs`; `FP-014` | PASS |
| F-043 | VF-012 | VS-017, VS-018 | `S8-FD`: divider/frame timing; `FP-002`, `FP-003` (bounded) | PASS |
| F-044 | VF-039 | VS-052, VS-059 | `S8-FD`: `test_vs052_simultaneous_push_pop`, `test_vs053_vs059_w1c_and_overflow`; `FP-005`, `FP-006` | PASS |
| F-045 | VF-036 | VS-060 | `S8-FD`: masking test | PASS |
| F-046 | VF-006 | VS-008 | `S8-FD` APB matrix (VS-008); `FP-016` | PASS |
| F-047 | VF-007 | VS-009, VS-010 | `S8-FD`: `test_random_apb_reads_active`, `test_vs010_rx_read_at_completion_full` | PASS |
| F-048 | VF-011 | VS-023 | `S8-FD`: single-clock analysis; `TR#single-clock` | PASS |

Traceability audit log: `flow/tasks/SPI_MASTER/S8_signoff/evidence/traceability_audit.log`
(48/48 F mapped, 39/39 VF must-pass, 39/39 VF with scenarios and evidence).

---

<a id="vf-index"></a>
## 4. VF evidence index (VF-001..VF-039)

All 39 VFs are must-pass. Simulation evidence is the S8 full re-run
(`scripts/tb_make.sh SPI_MASTER full ...` with fixed seeds; the named test is in
`S8-FD`). Formal evidence is the S8 `rtlctl formal` re-run plus the hash-verified
per-property S6 log. Analysis evidence is the S8 `tool_report.md` anchor plus the
named structural test.

| VF | Scenarios | Method | Concrete evidence (path + test/formal) | Command / seed | Result | Owner | Date |
|---|---|---|---|---|---|---|---|
| VF-001 | VS-001, VS-002, VS-011 | assertion + directed | `S8-FD`: `test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix`; `S6-AL`; `FP-011` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-002 | VS-003 | directed + assertion | `S8-FD` APB matrix; `FP-016` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-003 | VS-004 | directed | `S8-FD` APB matrix | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-004 | VS-005 | directed | `S8-FD` APB matrix | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-005 | VS-006, VS-007, VS-066 | assertion + directed + random | `S8-FD`: side-effect test, random APB traffic, boundary writes; `FP-011` | directed + seeds 1001-1120 | PASS | tb-engineer | 2026-12-10 |
| VF-006 | VS-008 | directed + assertion | `S8-FD` APB matrix; `FP-016` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-007 | VS-009, VS-010 | random + directed | `S8-FD`: `test_random_apb_reads_active`, `test_vs010_rx_read_at_completion_full` | directed + seeds 1001-1120 | PASS | tb-engineer | 2026-12-10 |
| VF-008 | VS-001, VS-012, VS-013 | directed + formal | `S8-FD`: reset values/release; `FP-017` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-009 | VS-014, VS-015 | directed + formal | `S8-FD`: reset during frame/hold; `FP-010` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-010 | VS-016 | directed | `S8-FD`: start-gating/preload | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-011 | VS-023 | analysis + assertion | `S8-FD`: `test_vs023_vs044_single_clock_one_cs_analysis`; `TR#single-clock` | full directed + lint/synth | PASS | signoff-auditor | 2026-12-10 |
| VF-012 | VS-017, VS-018, VS-065 | directed + assertion | `S8-FD`: divider/frame timing, boundary writes; `FP-002`, `FP-003` (bounded) | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-013 | VS-019 | directed + assertion | `S8-FD`: modes test; `FP-015` (bounded) | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-014 | VS-020, VS-021, VS-022, VS-064, VS-065 | directed + assertion + random | `S8-FD`: modes, mid-frame latch, random config, boundary writes; `FP-012` | directed + seeds 1001-1120 | PASS | tb-engineer | 2026-12-10 |
| VF-015 | VS-024, VS-025 | directed + formal + assertion | `S8-FD`: modes test; `FP-002` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-016 | VS-026 | directed + random | `S8-FD`: external-MISO/loopback test | full directed + seeds | PASS | tb-engineer | 2026-12-10 |
| VF-017 | VS-027, VS-028 | directed + assertion | `S8-FD`: modes test | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-018 | VS-029 | directed + assertion | `S8-FD`: modes test; `FP-019` (bounded) | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-019 | VS-030, VS-031, VS-067 | directed + random | `S8-FD`: external-MISO test, APB read backpressure | directed + seeds 1001-1120 | PASS | tb-engineer | 2026-12-10 |
| VF-020 | VS-032, VS-033 | directed + random | `S8-FD`: external-MISO/loopback test, loopback latch | directed + seeds | PASS | tb-engineer | 2026-12-10 |
| VF-021 | VS-034..VS-038, VS-067 | directed + formal + assertion | `S8-FD`: CS bursts, empty-boundary push, CS_HOLD/BUSY, backpressure; `FP-003` (bounded), `FP-004` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-022 | VS-039 | assertion + directed | `S8-FD`: CS_HOLD/BUSY; `FP-015` (bounded) | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-023 | VS-040, VS-041, VS-064 | directed + random | `S8-FD`: disable/retention, boundary writes | directed + seeds | PASS | tb-engineer | 2026-12-10 |
| VF-024 | VS-035, VS-042 | directed | `S8-FD`: CS bursts, disable/retention | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-025 | VS-045 | directed + random | `S8-FD` FIFO matrix; `TR#fifo-depth` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-026 | VS-046 | directed + formal | `S8-FD` FIFO matrix; `FP-005` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-027 | VS-047 | directed | `S8-FD` FIFO matrix | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-028 | VS-048, VS-010 | directed + random | `S8-FD` FIFO matrix, RX read at completion; `FP-007` | full directed + seeds | PASS | tb-engineer | 2026-12-10 |
| VF-029 | VS-049 | directed + assertion | `S8-FD` FIFO matrix; `FP-006` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-030 | VS-050, VS-051 | directed | `S8-FD`: disable/retention, start-gating/preload | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-031 | VS-053, VS-054, VS-066 | directed + formal | `S8-FD`: W1C/overflow, boundary writes; `FP-008` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-032 | VS-055, VS-056, VS-057 | directed + formal | `S8-FD`: threshold edges; `FP-009` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-033 | VS-058 | assertion + directed | `S8-FD`: TX_DONE/IRQ; `FP-007` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-034 | VS-059 | directed + assertion | `S8-FD`: W1C/overflow; `FP-007` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-035 | VS-054, VS-061 | formal + directed | `S8-FD`: boundary writes, TX_DONE/IRQ; `FP-008` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-036 | VS-060, VS-063 | directed | `S8-FD`: `test_vs060_vs063_int_en_masking` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |
| VF-037 | VS-061, VS-062 | assertion + formal | `S8-FD`: TX_DONE/IRQ, random IRQ equation; `FP-013` | directed + seeds 1001-1120 | PASS | tb-engineer | 2026-12-10 |
| VF-038 | VS-043, VS-044 | directed + assertion + analysis | `S8-FD`: start-gating/preload, single-clock/one-CS analysis; `TR#one-cs`; `FP-014` | full directed + synth | PASS | signoff-auditor | 2026-12-10 |
| VF-039 | VS-052, VS-059 | formal + assertion + directed | `S8-FD`: simultaneous push/pop, W1C/overflow; `FP-005`, `FP-006` | full directed, seed 1 | PASS | tb-engineer | 2026-12-10 |

---

<a id="hard-gates"></a>
## 5. Hard gate evidence (HG-001..HG-012)

| HG | Criterion | Result | Evidence | Waiver / note |
|---|---|---|---|---|
| HG-001 | 0 regression failures/timeouts/unwaived skips | PASS | smoke 70/70 (`S8-SM`), full 638/638 (`S8-FL`), `regression_counts.yaml` | none |
| HG-002 | 0 assertion failures | PASS | `S6-AL` 0 AssertionError / 0 failure markers; formal 24/24 (`S8-FR`) | simulation uses cocotb assertions; no SVA compiled in simulation |
| HG-003 | Lint 0 errors, warnings triaged | PASS | `S8-LINT`, 0 errors, 0 warnings; 4 local pragmas documented in S5-A4 | none |
| HG-004 | Synthesis no latch/multi-driver/undriven | PASS | `S8-SYN`, `CHECK` 0 problems; 1712 cells, 385 FF | 1 unique warning: 2x FIFO memory mapped to registers (planned) |
| HG-005 | 19/19 formal proven or approved bounded | PASS | `S8-FR` 24/24; `FP-003` 40/72 bmc, `FP-015` 24 bmc, `FP-019` 20/40 bmc | GAP-FORMAL-01: FP-015 bmc is the plan fallback; ACCEPT must re-accept |
| HG-006 | 217/217 functional, 104/104 cross accounting | PASS | `coverage_functional.txt` 217 hit; `coverage_cross.txt` 102 hit + 2 waived | CX-004 x2 approved; no unwaived hole |
| HG-007 | Line >= 95%, toggle >= 85% | PASS | `S8-CV` line 99.0% (103/104), toggle 92.1% (1601/1738) | 1 unreachable line; line gate met; W-COV-002 only if optimized |
| HG-008 | Every must-pass VF/F has evidence | PASS | sections 3-4; `traceability_audit.log` 48/48 F, 39/39 VF | GAP-DOC-01/02: stale vplan log names superseded by S8 index |
| HG-009 | Gate order and no blockers | PASS | `gates.yaml`; `rtlctl status` q=0 b=0 all stages; G1<G2<G3; ACCEPT pending | OBS-01 resolved (G1 spelling corrected 2026-12-10, metadata-only); OBS-02: G1/G2 review fields absent |
| HG-010 | Oracle/model health | PASS | `model_selftest.log` PASS; `S6-AL`; `waveform_checker.log` | model is transaction-level, not CS_HOLD pin oracle (R-002) |
| HG-011 | Fixed seeds and reproducible failures | PASS | `seeds_smoke.txt` 1-10, `seeds_full.txt` 1001-1120; no failure | none |
| HG-012 | Waiver approval and no wholesale waiver | PASS | section 7 waiver table; W-001, W-COV-001/002, CX-004 x2 | GAP-WAIVER-01: expiry field absent; ACCEPT review point |

---

<a id="regression"></a>
## 6. Regression evidence

Command:

```bash
scripts/tb_make.sh SPI_MASTER smoke \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/sim_smoke \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/artifacts
scripts/tb_make.sh SPI_MASTER full \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/sim_full \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/artifacts
```

| Tier | Seeds | Test executions | Pass | Fail | Timeout | Skip | Log |
|---|---:|---:|---:|---:|---:|---:|---|
| smoke | 1-10 | 70 | 70 | 0 | 0 | 0 | `S8-SM` |
| full directed | 1 | 38 | 38 | 0 | 0 | 0 | `S8-FD` |
| full random | 1001-1120 | 600 | 600 | 0 | 0 | 0 | `S8-FL` |
| full combined | 1 + 1001-1120 | 638 | 638 | 0 | 0 | 0 | `S8-FL` |

Exact signatures:

- `SMOKE: PASS (all seeds in seeds_smoke.txt)`; every seed `TESTS=7 PASS=7 FAIL=0 SKIP=0`.
- `FULL DIRECTED: PASS`; `TESTS=38 PASS=38 FAIL=0 SKIP=0`.
- `FULL SEEDS: PASS (120 seed(s))`; every seed `TESTS=5 PASS=5 FAIL=0 SKIP=0`.
- `FULL: PASS (directed suite + seeds)`.

S7 baseline was already 0 failures; S7 `failures.yaml` is an empty list and
`patches/` has no patch. S8 re-ran the same fixed lists and observed no new
failure, timeout, skip, or X/unknown mismatch.

---

## 7. Static checks

### 7.1 <a id="lint"></a>Lint

Command:

```bash
python3 -m rtlctl lint SPI_MASTER
```

Log: `S8-LINT`. Result: `status: pass (exit 0)`; Verilator 5.055 reports 0
errors and 0 warnings. Four targeted local pragmas are used and documented in
S5-A4: `PINCONNECTEMPTY` on the unused RX FIFO `pop_ok`, `UNUSEDSIGNAL` on
`PWDATA[31:16]`, `UNUSEDSIGNAL` on the latched `mode_q[1]`, and
`SYNCASYNCNET` on the reset synchronizer. There is no global `-Wno` waiver.

### 7.2 <a id="synthesis"></a>Synthesis

Command:

```bash
python3 -m rtlctl synth SPI_MASTER --top spi_master_top
```

Log: `S8-SYN`. Result: `status: pass (exit 0)`.

- Yosys `CHECK` pass: **0 problems** (no latch, no multi-driver, no undriven
  net, no combinational loop).
- 1712 design cells including submodules; 385 flip-flops: 337 `$_DFFE_PN0P_`,
  45 `$_DFF_PN0_`, 3 `$_DFF_PN1_`.
- 5 submodules: one `spi_apb_regs`, one `spi_engine`, two `spi_fifo`, one
  `spi_reset_sync`.
- 1 unique warning (2 total): the two 16x8 FIFO arrays are mapped from `mem` to
  registers. This is the planned flop FIFO (`S5-A9`), not a RAM and not a
  registered read; the zero-wait APB path is preserved.
- Area: 385 FF is within the S2 ceiling of 500 FF. The generic cell count is
  consistent with the 800 LUT4-equivalent budget; no LUT4 mapping is claimed by
  the generic flow.

### 7.3 CDC/RDC

Single clock domain `PCLK`; `spi_sclk` is a generated data output and is never
used as a clock. The only reset-crossing structure is the two-flop
`spi_reset_sync` (async assert, sync deassert). No data CDC and no asynchronous
FIFO. `VS-023` and `TR#single-clock` are the analysis evidence.

### 7.4 Ports, CS, FIFO depth, SCLK maximum

- `TR#ports`: top-level port list is 15 ports and matches spec.md Table 2.1.
- `TR#one-cs`: exactly one `spi_cs_n` output; no second CS, no test/debug port.
- `TR#fifo-depth`: two 16x8 FIFOs; reset arrays and exact 5-bit level 0..16.
- `TR#sclk-max`: `DIV=0` gives `PCLK/2`; every frame has 16 SCLK edges / 8 bits.

---

<a id="coverage"></a>
## 8. Coverage

### 8.1 Functional and cross coverage

S8 coverage re-run command:

```bash
scripts/tb_make.sh SPI_MASTER coverage \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/coverage
```

Logs: `S8-CV` and `.../coverage/coverage/coverage.log`. The per-bin closure
source remains the S6 `coverage_functional.txt` / `coverage_cross.txt`; the S8
coverage log independently confirms the same in-process 217/217 and 102/104
plus the two approved waivers.

| Metric | Result | Source |
|---|---|---|
| Functional bins | 217/217 hit | `S6_tb/sim/results/coverage_functional.txt` (grep count 217 `hit`) |
| Cross bins | 102/104 hit + 2 approved waivers = 104/104 accounted | `S6_tb/sim/results/coverage_cross.txt` |
| Unwaived functional holes | 0 | same |
| Unwaived cross holes | 0 | same |
| Coverage-instrumented directed tests | 38/38 PASS | `.../coverage/coverage/coverage.log` |

The in-process coverage summary is emitted by the directed suite
(`test_coverage_registration_report`); the 120 random seed runs are separate
simulator processes and their hits are not aggregated. The directed suite alone
already reaches 217/217 and 102/104 + 2 waivers, so closure is not dependent on
seed aggregation. This provenance limitation is recorded as OBS-03.

### 8.2 <a id="coverage-holes"></a>Coverage holes and waivers

| Hole | Size | Disposition | Evidence |
|---|---|---|---|
| `CX-004/rx_full0_discard` | 1 cross bin | Approved waiver CW-PROP-001; logically impossible under F-030 + pre-cycle FIFO qualification | `coverage_waivers_proposed.md`; `coverage_cross.txt` `waived` |
| `CX-004/rx_full1_push` | 1 cross bin | Approved waiver CW-PROP-002; logically impossible under F-030 + pre-cycle FIFO qualification | same |
| `spi_engine.sv` illegal-state default branch | 1 line | Unreachable from reset; FP-001 recovery companion proves legality/recovery. W-COV-002 nominally covers this line/toggle only if synthesis optimizes the branch; this synthesis keeps it and the line gate is still met, so no line waiver is required. | `coverage_line_toggle.txt`; `FP-001-recovery.log` |

There is **no unwaived functional or cross hole**. The two CX-004 bins remain
registered in `coverage.yaml`; they were not deleted.

### 8.3 <a id="code-coverage"></a>Code coverage

| Scope | Line | Toggle |
|---|---:|---:|
| **Overall** | **99.0% (103/104)** | **92.1% (1601/1738)** |
| `spi_apb_regs` | 100.0% (28/28) | 88.3% (505/572) |
| `spi_engine` | 98.5% (64/65) | 100.0% (338/338) |
| `spi_fifo` | 100.0% (8/8) | 100.0% (350/350) |
| `spi_master_top` | — (included in total) | 85.0% (398/468) |
| `spi_reset_sync` | 100.0% (3/3) | 100.0% (10/10) |

HG-007 targets (line >= 95%, toggle >= 85%) are met. Branch/expression coverage
is not instrumented (`0/0`); branch coverage is report-only per Q-S4-5. The
single uncovered line is the illegal-state default branch in `spi_engine.sv`,
unreachable from reset by construction; FP-001 recovery is the safety evidence.
W-COV-002 is the approved waiver scope for this branch only if it is optimized;
this synthesis keeps the branch, and no line-coverage waiver is required because
the 95% line gate is met. No other line/toggle waiver is claimed.

---

<a id="formal"></a>
## 9. Formal evidence

Command:

```bash
python3 -m rtlctl formal SPI_MASTER
```

Log: `S8-FR`. S8 re-ran all 24 sby configs; all 24 pass. The 19 must-pass
properties are FP-001..FP-019; the extra run is the FP-001 illegal-state
recovery companion.

| Property | Requirements | Mode | Depth | Result | Evidence |
|---|---|---|---:|---|---|
| FP-001 | F-016, F-042 | prove / k-induction | 12 | PASS | `FP-001.log` |
| FP-001-recovery | F-016, F-042 | prove / k-induction | 6 | PASS | `FP-001-recovery.log` |
| FP-002 | F-016, F-043 | prove / k-induction | 40 / 72 | PASS | `FP-002_div0.log`, `FP-002_div1.log` |
| FP-003 | F-013, F-022 | **bmc (bounded)** | 40 / 72 | PASS | `FP-003_div0.log`, `FP-003_div1.log` |
| FP-004 | F-022, F-023 | prove / k-induction | 10 | PASS | `FP-004.log` |
| FP-005 | F-028, F-029, F-044 | prove / k-induction | 20 | PASS | `FP-005.log` |
| FP-006 | F-031, F-044 | prove / k-induction | 14 | PASS | `FP-006.log` |
| FP-007 | F-030, F-036, F-037 | prove / k-induction | 20 | PASS | `FP-007.log` |
| FP-008 | F-038 | prove / k-induction | 10 | PASS | `FP-008.log` |
| FP-009 | F-035, F-041 | prove / k-induction | 20 | PASS | `FP-009.log` |
| FP-010 | F-010 | prove / k-induction | 24 | PASS | `FP-010.log` |
| FP-011 | F-002, F-003, F-006 | prove / k-induction | 6 | PASS | `FP-011.log` |
| FP-012 | F-015, F-026 | prove / k-induction | 24 / 40 | PASS | `FP-012_div0.log`, `FP-012_div1.log` |
| FP-013 | F-040 | prove / k-induction | 6 | PASS | `FP-013.log` |
| FP-014 | F-011, F-042 | prove / k-induction | 12 | PASS | `FP-014.log` |
| FP-015 | F-014, F-023 | **bmc (bounded)** | 24 | PASS | `FP-015.log` |
| FP-016 | F-004, F-046 | prove / k-induction | 6 | PASS | `FP-016.log` |
| FP-017 | F-009 | prove / k-induction | 8 | PASS | `FP-017.log` |
| FP-018 | F-027, F-044 | prove / k-induction | 8 | PASS | `FP-018.log` |
| FP-019 | F-019 | **bmc (bounded)** | 20 / 40 | PASS | `FP-019_div0.log`, `FP-019_div1.log` |

Bounded properties and residual risk:

- **FP-003**: `bmc` depth 40 at DIV=0 and depth 72 at DIV=1. It covers at least
  one complete frame and the CS setup/hold relation. DIV > 1 is simulation
  evidence (VS-017/VS-018), not formal.
- **FP-015**: `bmc` depth 24 (plan depth 8, increased so CS_HOLD is reachable
  from reset). It proves the BUSY/CS/SCLK relation for the bounded trace, not
  unbounded induction. This is the plan's fallback path; see GAP-FORMAL-01.
- **FP-019**: `bmc` depth 20 at DIV=0 and depth 40 at DIV=1. It covers one
  complete DIV=1 frame; DIV > 1 is simulation evidence.

Assumption audit:

- A source-level grep over `S6_tb/formal/*.sv` and `*.sby` finds **no `assume`
  statements**. The plan's APB-compliant-master and free-MISO environment is
  modeled by free inputs/structure, not by a property premise.
- The generated Yosys `formalff` SMT2 contains standard initial-state
  constraints (`yosys-smt2-assume`), not user property assumptions. These do
  not remove a property; they define the formal initial state / reset handling.
- No property assumes its own conclusion. FP-001's illegal-state recovery is a
  separate fault-injection companion, not an assumption in the main proof.

---

<a id="waivers"></a>
## 10. Waivers

| ID | Scope | Owner | Rationale | Impact | Review point | Expiry | Approval |
|---|---|---|---|---|---|---|---|
| W-001 | Mid-burst CPOL/MODE change while `spi_cs_n` low | G3 reviewer (waived_by); risk owner software integration + verif-planner | G2-R2 declares this an unsupported software use case; MODE/CPOL/LOOPBACK must change only while `STATUS.BUSY=0`. Testing a specific mid-burst CPOL waveform would test undefined protocol behavior. | One unsupported case is not a pass/fail test; idle-time mode changes and all normal mode/divider bins remain mandatory. Residual risk R-001. | G3; re-check at ACCEPT | Not recorded in source; ACCEPT is the revalidation point | Waived by G3 reviewer 2026-12-09T11:00Z |
| W-COV-001 | `CX-001` bin `mode_change_during_burst_cpol_flip` | G3 reviewer | Same G2-R2 unsupported-case rationale; the bin is excluded as undefined behavior. | One cross bin is not simulated; all 24 registered CX-001 mode/div bins are hit. | G3; re-check at ACCEPT | Not recorded in source; ACCEPT is the revalidation point | Approved by G3 reviewer 2026-12-09T11:00Z |
| W-COV-002 | Line/toggle of illegal state `2'b11` recovery branch, only if synthesis optimizes it | G3 reviewer | The encoding is unreachable from reset; FP-001 proves legality and the recovery companion proves recovery. | A small line/toggle gap may remain; safety property is the evidence. | G3; re-check at ACCEPT | Not recorded in source; ACCEPT is the revalidation point | Approved by G3 reviewer 2026-12-09T11:00Z |
| CX-004/rx_full0_discard (CW-PROP-001) | RX FIFO not full at completion + discard | verif-planner; approved by G3/ACCEPT reviewer | F-030 requires a push when the pre-cycle FIFO is not full; discard only exists at full. Logically impossible. | One cross bin is waived; the bin remains registered. | G3/ACCEPT | Not recorded in source; ACCEPT is the revalidation point | Approved by G3/ACCEPT reviewer 2026-12-10 |
| CX-004/rx_full1_push (CW-PROP-002) | RX FIFO full at completion + push | verif-planner; approved by G3/ACCEPT reviewer | Pre-cycle occupancy rejects the push when full even if a same-cycle read pops; outcome is always discard + RX_OVF. Logically impossible. | One cross bin is waived; the bin remains registered. | G3/ACCEPT | Not recorded in source; ACCEPT is the revalidation point | Approved by G3/ACCEPT reviewer 2026-12-10 |

No must-pass `VF-xxx` or `F-xxx` is waived wholesale. W-001 is an unsupported
case, not a feature waiver. W-COV-001 is one special cross bin; all other
CX-001 bins are hit. W-COV-002 is only the illegal-state line/toggle gap.
CX-004's two bins are logically impossible under the frozen spec and pre-cycle
policy; the other two CX-004 bins are hit. GAP-WAIVER-01 records that the
source records do not contain an explicit expiry field; ACCEPT is the review
point and must confirm/set it.

---

<a id="reproduction"></a>
## 11. Reproduction

### 11.1 Tool versions (from `toolcheck.log`)

| Tool | Version |
|---|---|
| Verilator (signoff simulator) | 5.055 devel rev v5.054-573-g822dc1e5a (mod) |
| Icarus Verilog (compatibility only) | 12.0 (stable) |
| Yosys | 0.71+218 (git sha1 6291ebf7e) |
| SBY | v0.71-7-gb21f778 |
| cocotb | 2.1.0 |
| Python | 3.12.3 |
| GNU Make | 4.3 |
| Git | 2.43.0 |

### 11.2 Exact S8 commands

```bash
# Model self-test (unittest wrapper because the shell policy denies arbitrary script paths)
python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
  -p 'model_selftest_test.py' -v

# Regression (S8-owned results; ARTIFACTS_DIR also S8-owned)
scripts/tb_make.sh SPI_MASTER smoke \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/sim_smoke \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/artifacts
scripts/tb_make.sh SPI_MASTER full \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/sim_full \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/artifacts

# Coverage (S8-owned results)
scripts/tb_make.sh SPI_MASTER coverage \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/coverage

# Static and formal
python3 -m rtlctl lint SPI_MASTER
python3 -m rtlctl synth SPI_MASTER --top spi_master_top
python3 -m rtlctl formal SPI_MASTER

# Hash + traceability audits (unittest wrappers)
python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
  -p 'audit_hashes_test.py' -v
python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
  -p 'audit_traceability_test.py' -v

# Delivery build + hash verification
python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
  -p 'build_delivery_test.py' -v
```

Reproduce a single seed/test:

```bash
make -C flow/tasks/SPI_MASTER/S6_tb/sim run TEST=<test> SEED=<seed>
```

Seed files: `S6_tb/sim/seeds_smoke.txt` = 1-10; `seeds_full.txt` = 1001-1120.
Never reorder, replace, or reduce them.

### 11.3 Icarus compatibility attempt

Two attempts were made:

1. `scripts/tb_make.sh SPI_MASTER SIM=icarus MODULE=test_spi_smoke ...`
   failed at compile because the shared Makefile passes Verilator-only
   `EXTRA_ARGS = --timing -Wno-fatal` to `iverilog`; exact error:
   `iverilog: invalid option -- '-'` (`icarus.log`).
2. With `EXTRA_ARGS=` the RTL compiled (with "sorry: constant selects in
   always_* processes" warnings), but `vvp`/cocotb failed at Python embedding:
   `PYTHONHOME=/data/opencode/tools/oss-cad-suite`, `sys.executable=.../tabbypy3`,
   `Failed to initialize Python`, `failed to get the Python codec of the
   filesystem encoding` (`icarus_retry.log`).

Result: **not run**. This is a tool-flow/cocotb-Icarus environment limitation,
not an RTL compile failure. Verilator remains the signoff simulator (R-009).
Icarus is not used as evidence for any must-pass item.

---

<a id="residual-risk"></a>
## 12. Residual risks

### 12.1 Signoff residual risks R-001..R-009

| ID | Risk | Impact | Mitigation / disposition | Accepted by |
|---|---|---|---|---|
| R-001 | Mid-burst CPOL/MODE change unsupported | Slave may see a protocol violation if software changes CPOL while BUSY=1 | G2-R2 software constraint; idle-time mode tests; W-001/W-COV-001; ACCEPT revalidation | G3 reviewer; ACCEPT pending |
| R-002 | S1 model is not cycle-accurate for CS_HOLD/pin timing | A model-based CS_HOLD comparison could false-fail or hide a CS bug | Waveform checker and F-023; model only at transaction boundaries; FP-003/004/015 | tb-engineer |
| R-003 | Formal DIV abstraction (FP-002/003/012/019 at DIV=0/1) | A bug only at large DIV could escape formal | VS-017/VS-018 sweep 0,1,3,15,255,65535; one full DIV=65535 frame in full regression; formal is an abstraction, not an F-013 waiver | tb-engineer |
| R-004 | DIV=65535 full frame only in full regression | Smoke may miss an end-of-frame max-divider bug | Full regression runs one complete DIV=65535 frame; smoke measures setup + first two edges | tb-engineer |
| R-005 | External MISO timing is a system constraint | Board delay/slave clock-to-out not modeled; real board may violate DIV=0 window | Spec requires slave to meet half-period; software increases DIV for slow slaves; integration note | system integration |
| R-006 | 4-core / 3 GB memory pressure | Four workers + formal could exhaust memory and cause timeouts | At most 4 sim workers; formal serial after simulation; no timeout observed | tb-engineer |
| R-007 | Illegal-state branch may be optimized | Simulation cannot toggle `2'b11` if optimized | FP-001 proves legality; FP-001-recovery proves recovery; W-COV-002 covers line/toggle only | signoff-auditor |
| R-008 | S1 model same-cycle API ordering | TB could predict an ordering the model does not define | RTL pins/FP-008 define same-cycle set/W1C; TB does not use model for that race | tb-engineer |
| R-009 | Icarus is compatibility-only; S8 Icarus attempt failed | A tool-specific construct/timing difference is not checked by Icarus | Verilator is signoff simulator; Icarus result reported as not run; no must-pass item depends on it | signoff-auditor |

### 12.2 S7 carried items RR-01..RR-15

| ID | Carried item | S8 disposition |
|---|---|---|
| RR-01 | CX-004 `rx_full0_discard`, `rx_full1_push` | Approved waivers, 102/104 + 2 = 104/104; not holes |
| RR-02 | FP-003 CS setup/hold | Bounded `bmc` 40/72; cited, not called unbounded |
| RR-03 | FP-015 BUSY/CS/SCLK | Bounded `bmc` 24; GAP-FORMAL-01 |
| RR-04 | FP-019 MOSI sample/shift | Bounded `bmc` 20/40; DIV>1 is simulation |
| RR-05 | W-001 mid-burst CPOL/MODE | Unsupported case, waived; R-001 |
| RR-06 | S1 model CS_HOLD coarse granularity | Model is transaction oracle; waveform checker owns pin timing |
| RR-07 | Formal DIV abstraction | Recorded R-003; no formal claim for DIV>1 |
| RR-08 | External MISO setup/hold | System integration constraint, out of block scope |
| RR-09 | Full DIV=65535 frame | Required full-regression item; full re-run includes it |
| RR-10 | 4-core/3 GB memory pressure | Full re-run completed; formal serialized; no OOM/timeout |
| RR-11 | Illegal FSM encoding `2'b11` | FP-001 + recovery; W-COV-002 only line/toggle |
| RR-12 | S1 model same-cycle API ordering | TB constraint; FP-008/VS-054 define the race |
| RR-13 | Icarus compatibility-only | Attempted and not run; Verilator is signoff |
| RR-14 | W-COV-001 approved metadata | Recorded; not an open CX-001 hole |
| RR-15 | Formal harness deviations | Cited in formal README/S6-A8..A14; FP-015 bmc flagged |

### 12.3 What is not covered

- **Timing closure / STA**: no placed-and-routed timing, no nextpnr/STA run.
  S3 timing is an estimate; S8 reports Yosys cell counts only. The 50 MHz
  target is not claimed closed by STA.
- **Board-level SPI timing**: external slave setup/hold, board delay, and
  clock-to-out are out of block scope (R-005).
- **Formal DIV > 1**: FP-002/003/012/019 fix DIV=0/1; DIV 2..65535 is
  simulation evidence (R-003).
- **Icarus**: not run due the cocotb Python embedding failure; Verilator only
  (R-009).
- **Mid-burst CPOL/MODE**: unsupported case, waived (R-001).
- **CDC/RDC**: none by design (single clock); only the reset synchronizer.
- **Scan/DFT, power, clock gating**: out of scope per task.yaml.
- **Code coverage**: line/toggle only; branch/expression not instrumented.
- **Random-seed coverage aggregation**: the directed suite closes all bins;
  seed hits are not aggregated (OBS-03).

---

<a id="gaps"></a>
## 13. Gaps and observations

| ID | Type | Finding | Impact | Disposition |
|---|---|---|---|---|
| GAP-DOC-01 | Documentation | `vplan.yaml` evidence fields name 119 per-scenario `VS-*.log` files that were not materialized. | No missing verification: the scenarios are implemented as named cocotb tests in `S8-FD`/`S6-FD`. | S8 index supplies the concrete path + test name; ACCEPT reviewer should note the vplan path drift. |
| GAP-DOC-02 | Documentation | `vplan.yaml` names 12 per-domain `assertions_*.log` files that were not materialized. | S6 uses cocotb assertions, `SpiMonitor.assert_clean()`, and one honest `assertions.log`; the separate logs are not required evidence. | S8 cites `S6-AL` + test-level assertions; ACCEPT reviewer should note the drift. |
| GAP-WAIVER-01 | Waiver metadata | W-001, W-COV-001/002, and the CX-004 waivers do not record an explicit `expiry` field. | The review point is G3/ACCEPT; approval exists. | ACCEPT reviewer must confirm/set expiry; no waiver is unapproved. |
| GAP-FORMAL-01 | Formal plan | FP-015 was planned as `prove` (depth 8); S6 used `bmc` depth 24 as the plan's fallback because induction needs the full edge-history invariant. | The bounded proof covers CS_HOLD reachability but is not unbounded. | S6-A9/S7 RR-03 record it; ACCEPT reviewer must explicitly re-accept the fallback. |
| OBS-01 | Gate metadata | **Resolved 2026-12-10**: G1 `approved_by` corrected from `Gl-reviewer` to `G1-reviewer`; metadata-only, approval unchanged; G1 `manifest_sha256` refreshed to `af9ab466...18068a1`. | No gate-order or self-approval issue; approver is distinct from owner. | Closed; correction recorded in `gates.yaml` and this index. |
| OBS-02 | Gate metadata | G1/G2 `gates.yaml` entries have no `review_report`/`review_sha256`. | The task brief and G3 record require the G3 review report only; G1/G2 approvals are recorded. | Observation only; no gate-order failure. |
| OBS-03 | Coverage provenance | Coverage summary is emitted by the 38-test directed suite; 120 random seed processes are not aggregated into it. | Directed suite alone reaches 217/217 and 102/104 + 2 waivers; closure is unaffected. | Report the provenance, do not claim seed aggregation. |
| OBS-04 | Tool compatibility | Icarus compile reached `vvp` but cocotb Python embedding failed. | No must-pass evidence depends on Icarus. | Report as not run; Verilator signoff. |

---

## 14. Signoff checklist (SC-001..SC-013)

| ID | Item | Status | Evidence |
|---|---|---|---|
| SC-001 | G1/G2 approved; G3 approved by human | PASS | `gates.yaml`; G3 review hash matches |
| SC-002 | Smoke green, directed + 10 seeds, <2 min | PASS | 70/70, `S8-SM`; S7 measured 8 s warm |
| SC-003 | Full green: 120 seeds, all scenarios, 0 fail/timeout/skip | PASS | 638/638, `S8-FL` |
| SC-004 | Assertions 0 failures in simulation and formal | PASS | `S6-AL`; `S8-FR` 24/24 |
| SC-005 | Lint 0 errors, warnings triaged | PASS | `S8-LINT` |
| SC-006 | Synthesis no latch/multi-driver/undriven | PASS | `S8-SYN` CHECK 0 problems |
| SC-007 | Formal 19/19 pass or approved fallback | PASS | `S8-FR`; FP-003/015/019 bounded |
| SC-008 | Functional/cross coverage closed or waived | PASS | 217/217; 102/104 + 2 approved |
| SC-009 | Code coverage targets met or explained | PASS | line 99.0%, toggle 92.1% |
| SC-010 | Every must-pass VF and F has evidence | PASS | sections 3-4; traceability audit |
| SC-011 | Residual risks recorded, including W-001 and DIV abstraction | PASS | section 12 |
| SC-012 | `deliver/` self-contained: RTL, TB, regmap, integration notes | PASS | `deliver/SPI_MASTER/`; 41 SHA256SUMS entries |
| SC-013 | No open blocker in any stage manifest | PASS | `rtlctl status` q=0 b=0 |

---

## 15. ACCEPT handoff

The S8 evidence is ready for human review. The agent has **not** run
`rtlctl gate`; ACCEPT stays pending. The next commands are for the
gate-reviewer/orchestrator and the human:

```bash
# 1) gate-reviewer/orchestrator: generate the deterministic ACCEPT review report
python3 -m rtlctl review SPI_MASTER ACCEPT

# 2) human: approve ACCEPT with the review report
python3 -m rtlctl gate SPI_MASTER ACCEPT --by "<human reviewer>" \
  --review-report reviews/ACCEPT-review.md
```

If the ACCEPT reviewer wants the known documentation gaps (GAP-DOC-01/02,
GAP-WAIVER-01, GAP-FORMAL-01) resolved in the source artifacts, those changes
belong to the S4 verif-planner owner (new G3-reviewed revision), not to S8. They
do not change the verification result or the delivered RTL/TB.
