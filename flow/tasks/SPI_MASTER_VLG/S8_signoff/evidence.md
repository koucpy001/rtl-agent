# Evidence index: SPI_MASTER_VLG S8 signoff

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S8_signoff` |
| Owner | `signoff-auditor` |
| Audit date | `2026-12-10` |
| Gate | `ACCEPT` (pending, human-only) |
| Verdict | **PASS** for the S8 evidence audit; ACCEPT remains a human decision |
| S8 evidence root | `flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/` |

Every claim below has a command, a seed, or a file path behind it. The S8
re-runs were written only under `S8_signoff/evidence/`; the post-rerun hash
audit proves no S6/S7 hashed artifact was modified (section 2).

Path abbreviations:

- `S8-SM` = `evidence/sim_smoke/smoke.log`
- `S8-FD` = `evidence/sim_full/full_directed.log`
- `S8-FS` = `evidence/sim_full/full_seeds.log`
- `S8-FL` = `evidence/sim_full/full.log`
- `S8-FR` = `evidence/formal_rerun.log`
- `S8-CV` = `evidence/coverage/coverage_line_toggle.txt`
- `S8-LINT` = `evidence/lint.log`
- `S8-SYN` = `evidence/synth.log`
- `S8-SYN2001` = `evidence/synth_strict_v2001.log`
- `S6-FD` = `S6_tb/sim/results/full_directed.log`
- `S6-SVFD` = `S6_tb/sim/results/dut_sv_full/full_directed.log`
- `FP` = `S6_tb/formal/FP-xxx.log`
- `EQ` = `S6_tb/equivalence.md`

---

## 0. Verdict summary

- Gate order: G1 (08:17:55) -> G2 (08:20:39) -> G3 (08:20:40) approved; ACCEPT
  pending. No stage blocker and no unresolved S0-S7 question. **PASS**.
- Hash audit: 156/156 hashed outputs across S0-S7 match their manifests after
  all S8 re-runs; gate manifest/review hashes match, including `SPI_MASTER`
  ACCEPT. **PASS**.
- Regression: smoke 70/70, full directed 38/38, full seeds 600/600, combined
  638/638; 0 fail, 0 timeout, 0 skip. **PASS**.
- Static: lint 0 errors / 0 warnings; synthesis `check` 0 problems; no latch,
  multi-driver, undriven net, or combinational loop; 385 FF / 1712 cells on
  both SV and VLG. **PASS**.
- Formal: 24/24 sby runs pass, 19/19 must-pass properties. FP-003/FP-015/
  FP-019 are bounded `bmc` at the plan-sanctioned depths. **PASS with
  re-accept** (GAP-FORMAL-01).
- Coverage: functional 217/217; cross 102/104 + 2 approved CX-004 waivers =
  104/104; line 99.0% (103/104); toggle 92.1% (1601/1738). **PASS**.
- Equivalence: SV 638/638 and VLG 638/638; per-test/coverage comparator PASS;
  formal and structural profiles identical; no claimed waveform diff. **PASS**.
- Icarus: directed smoke test PASS under Icarus 12.0; strict `-g2001` compile
  PASS. **PASS** as a compatibility check, not signoff evidence.
- Delivery: `deliver/SPI_MASTER_VLG/` 41 files, byte-identical to S5/S6
  sources, `SHA256SUMS` re-verified, delivery-tree smoke 70/70. **PASS**.
- Documentation gaps: GAP-DOC-01/02 (inherited vplan evidence path names not
  materialized), GAP-WAIVER-01 (expiry field absent), GAP-FORMAL-01 (bounded
  FP-003/FP-015/FP-019). See section 14.

---

<a id="gate-history"></a>
## 1. Gate history and approval records

### 1.1 VLG gate records (exact fields)

| Gate | status | approved_by | approved_at | note | manifest_sha256 | review_report | review_sha256 |
|---|---|---|---|---|---|---|---|
| G1 | approved | `SPI reviewer` | `2026-12-10T08:17:55+00:00` | G1 inherited from SPI_MASTER; Inherited from the frozen SPI_MASTER artifacts; reuse declaration only, no new design content. | `9f891ac76da3ed04212957f39fcd18e975063b5e617bd9e80547fb8724a67a9c` | `flow/tasks/SPI_MASTER_VLG/reviews/G1-review.md` | `ed7de8e40e79984114d02da5847ae5a5e83df5ff5c8bb32679aba56081c665dd` |
| G2 | approved | `SPI reviewer` | `2026-12-10T08:20:39+00:00` | G2 inherited from SPI_MASTER; Inherited from the frozen SPI_MASTER artifacts; reuse declaration only, no new design content. | `a25b268ef26c4420369aa0c703d9145bc83cbcc4dfede9d286b878c342cb3c17` | `flow/tasks/SPI_MASTER_VLG/reviews/G2-review.md` | `55440047c5a53361f9450f9c350929a9faee2e24c27f5f34faab5bc259960a98` |
| G3 | approved | `SPI reviewer` | `2026-12-10T08:20:40+00:00` | G3 inherited from SPI_MASTER; Inherited from the frozen SPI_MASTER artifacts; reuse declaration only, no new design content. | `dfae2895d6429f273530f2acb0b4853dc0f9ac5808e0c729fcd7fe76b9c07da9` | `flow/tasks/SPI_MASTER_VLG/reviews/G3-review.md` | `ecda154558cde941f76856a4a3fe1c991f5f6b8820c51e3e2058a1dbd9cab8bc` |
| ACCEPT | pending | null | null | null | null | null | null |

All three review reports recommend **PASS**:

- `G1-review.md`: 11 deterministic checks PASS, 7 evidence paths exist.
- `G2-review.md`: 11 deterministic checks PASS, 8 evidence paths exist.
- `G3-review.md`: 11 deterministic checks PASS, 9 evidence paths exist.

### 1.2 Dependency: `SPI_MASTER` ACCEPT

| Field | Value |
|---|---|
| status | approved |
| approved_by | `SPI reviewer` |
| approved_at | `2026-12-10T03:34:00+00:00` |
| note | `ACCEPT: waivers revalidated at ACCEPT; FP-015 bmc d24 re-accepted; vplan doc drift accepted; Icarus not run (Verilator signoff); manifest_sha256 refreshed after the post-approval G1 metadata refresh (S8 manifest v5); approval decision, approved_by/at and review_sha256 unchanged` |
| manifest_sha256 | `69dd6ac2c59344dad86090d6e41b4274cb3462d157043bc7303c942db80cab80` |
| review_report | `flow/tasks/SPI_MASTER/reviews/ACCEPT-review.md` |
| review_sha256 | `8633de40155518ddfd0e6727b3ede927965dc5c6fb23173d01bc64a0061bc677` |

### 1.3 Observations

- Strict order G1 < G2 < G3 holds by timestamp; ACCEPT is pending and was not
  run by this agent.
- No gate is self-approved: `SPI reviewer` is distinct from every stage owner.
- `rtlctl status SPI_MASTER_VLG`: all S0-S7 `approved`, `q=0`, `b=0`; S8 was
  `draft` at audit start and is now `ready_for_review`.
- S0-S7 manifests have `blockers: []`; S0 `Q-VLG-1` and S6 `S6V-Q1/Q2` are
  `resolved` by a named human/engineer.

---

<a id="hash-audit"></a>
## 2. Manifest and gate hash audit

Command:

```bash
python3 -m unittest discover -s flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence \
  -p 'audit_hashes_test.py' -v
```

Log: `evidence/hash_audit_post.log` (after every S8 re-run). The same audit was
also executed before the re-runs (console: 159 entries, 156 hashed files, 0
fail, 0 missing).

| Stage | checked | pass | fail | missing | directory entries |
|---|---:|---:|---:|---:|---:|
| S0_intake | 1 | 1 | 0 | 0 | 0 |
| S1_spec | 5 | 5 | 0 | 0 | 0 |
| S2_arch | 3 | 3 | 0 | 0 | 0 |
| S3_microarch | 5 | 5 | 0 | 0 | 0 |
| S4_vplan | 5 | 5 | 0 | 0 | 0 |
| S5_rtl | 11 | 10 | 0 | 0 | 1 (`rtl/core`) |
| S6_tb | 125 | 124 | 0 | 0 | 1 (`tb`) |
| S7_debug | 4 | 3 | 0 | 0 | 1 (`patches`) |
| **Total** | **159** | **156** | **0** | **0** | **3** |

Gate hashes:

| Gate | recorded manifest_sha256 | current manifest_sha256 | review hash | result |
|---|---|---|---|---|
| VLG G1 | `9f891ac7…4a67a9c` | `9f891ac7…4a67a9c` | `ed7de8e4…81c665dd` | MATCH |
| VLG G2 | `a25b268e…c342cb3c17` | `a25b268e…c342cb3c17` | `55440047…259960a98` | MATCH |
| VLG G3 | `dfae2895…9b9c07da9` | `dfae2895…9b9c07da9` | `ecda1545…d9cab8bc` | MATCH |
| SPI_MASTER ACCEPT | `69dd6ac2…80cab80` | `69dd6ac2…80cab80` | `8633de40…1bc677` | MATCH |

Critical source hashes recomputed directly:

| Item | SHA-256 |
|---|---|
| `S5_rtl/rtl/core/spi_master_top.v` | `ffce312ba6cdab8f4be4dad199ac4b5c03d70b17553d7597349a3304e8bc4a1b` |
| `S5_rtl/rtl/core/spi_apb_regs.v` | `b9cc40b59b618124fd1f31ee9ba07b56376c4668c0f32078e129b78f30e15514` |
| `S5_rtl/rtl/core/spi_fifo.v` | `2b94e6044101b6545c6f0f5d72241fa537de3fc28145770e2df962c4696ac155` |
| `S5_rtl/rtl/core/spi_engine.v` | `a6d74411f9e95837ba730a2efba471de7a9ca1f5105c991ebaa66e84235c8f69` |
| `S5_rtl/rtl/core/spi_reset_sync.v` | `e65111ff949979df77cbf05ad5efbb6b7d4c1f38cc439246fd8e1e107acd630c` |
| `S4_vplan/vplan.yaml` | `3dbf2d3ee8f595f2b68bd05269570a2458d2c59858000f00ac7231017445224d` |
| `S4_vplan/coverage.yaml` | `9dcafb3ec25db9cc8ca887575eefa32d1adb1da73bee6d7319e3a0f43565b596` |
| `S4_vplan/formal.yaml` | `42acba309dde157bd0365ad405f8b6908c950a5bad01ea21dfa41e493b8c467b` |
| `S4_vplan/signoff.yaml` | `80f8874c5caa0e3867c862a3f62c5e5a712bbbdceb22e2b749c9a4a7556ae22c` |

The audit is the proof that the S8 simulation/coverage/formal re-runs did not
modify S6/S7 hashed artifacts. `rtlctl formal` regenerates only sby work
directories; it does not rewrite `FP-*.log` or `formal_summary.log`.

---

<a id="traceability"></a>
## 3. Requirement -> verification feature matrix (F-001..F-048)

Command:

```bash
python3 -m unittest discover -s flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence \
  -p 'audit_traceability_test.py' -v
```

Log: `evidence/traceability_audit.log`. Result: **48/48 F mapped**, **39/39 VF
must-pass**, **67/67 scenarios referenced**, and every cited VLG test exists in
the S8 directed XML with a PASS status. Plan counts re-derived from the YAML:
33 functional coverpoints / 217 bins, 11 cross coverpoints / 104 bins,
4 analysis checks, 19 formal properties.

The evidence column uses VLG test aliases defined below; formal evidence is the
S8 rerun plus the hash-verified per-property S6 log. All rows are PASS.

Test aliases (all in `S8-FD`; full names from `S6_tb/tb/test_spi_full.py`):

| Alias | Full cocotb test name |
|---|---|
| `T-APB` | `test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix` |
| `T-SIDE` | `test_vs006_side_effect_only_in_access_phase` |
| `T-RAND-APB` | `test_random_apb_traffic` |
| `T-BOUND` | `test_vs064_vs065_vs066_boundary_writes` |
| `T-RD-ACTIVE` | `test_random_apb_reads_active` |
| `T-RX10` | `test_vs010_rx_read_at_completion_full` |
| `T-RESET` | `test_vs012_vs013_reset_values_and_release` |
| `T-RESET-FRAME` | `test_vs014_vs015_reset_during_frame_and_hold` |
| `T-START` | `test_vs016_vs043_vs051_start_gating_and_preload` |
| `T-STRUCT` | `test_vs023_vs044_single_clock_one_cs_analysis` |
| `T-DIV` | `test_vs017_vs018_divider_and_frame_timing` |
| `T-MODES` | `test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes` |
| `T-LATCH` | `test_vs021_midframe_config_latch` |
| `T-RAND-CFG` | `test_random_config_latch` |
| `T-MISO` | `test_vs026_vs030_vs031_vs032_external_miso_and_loopback` |
| `T-LOOP-LATCH` | `test_vs033_loopback_selection_latched` |
| `T-BURST` | `test_vs034_vs035_vs036_vs037_cs_bursts` |
| `T-EMPTY` | `test_vs037_empty_fifo_boundary_push` |
| `T-CSHOLD` | `test_vs038_vs039_cs_hold_busy` |
| `T-FIFO` | `test_vs045_vs046_vs047_vs048_vs049_fifo_matrix` |
| `T-W1C` | `test_vs053_vs059_w1c_and_overflow` |
| `T-THRESH` | `test_vs055_vs056_vs057_threshold_edges` |
| `T-TXDONE` | `test_vs058_vs061_tx_done_timing_and_irq` |
| `T-MASK` | `test_vs060_vs063_int_en_masking` |
| `T-PUSHPOP` | `test_vs052_simultaneous_push_pop` |
| `T-BP` | `test_vs067_apb_read_backpressure` |
| `T-DISABLE` | `test_vs040_vs041_vs042_vs050_disable_and_retention` |
| `T-IRQ` | `test_random_irq_equation` |

| F | VF | Scenarios | VLG evidence (test / formal) | Result |
|---|---|---|---|---|
| F-001 | VF-001 | VS-001, VS-002, VS-011 | `T-APB`; `FP-011` | PASS |
| F-002 | VF-001 | VS-001, VS-002, VS-011 | `T-APB`; `FP-011` | PASS |
| F-003 | VF-001 | VS-001, VS-002, VS-011 | `T-APB`; `FP-011` | PASS |
| F-004 | VF-002 | VS-003 | `T-APB`; `FP-016` | PASS |
| F-005 | VF-003 | VS-004 | `T-APB` | PASS |
| F-006 | VF-005 | VS-006, VS-007, VS-066 | `T-SIDE`, `T-RAND-APB`, `T-BOUND`; `FP-011` | PASS |
| F-007 | VF-004 | VS-005 | `T-APB` | PASS |
| F-008 | VF-008 | VS-001, VS-012, VS-013 | `T-RESET` | PASS |
| F-009 | VF-008 | VS-012, VS-013 | `T-RESET`; `FP-017` | PASS |
| F-010 | VF-009 | VS-014, VS-015 | `T-RESET-FRAME`; `FP-010` | PASS |
| F-011 | VF-010 | VS-016 | `T-START`; `FP-014` | PASS |
| F-012 | VF-011 | VS-023 | `T-STRUCT`; lint/synth (section 7) | PASS |
| F-013 | VF-012 | VS-017, VS-018, VS-065 | `T-DIV`, `T-BOUND`; `FP-003` (bounded) | PASS |
| F-014 | VF-013 | VS-019 | `T-MODES`; `FP-015` (bounded) | PASS |
| F-015 | VF-014 | VS-020, VS-021, VS-022, VS-064, VS-065 | `T-MODES`, `T-LATCH`, `T-RAND-CFG`, `T-BOUND`; `FP-012` | PASS |
| F-016 | VF-015 | VS-024, VS-025 | `T-MODES`; `FP-001`, `FP-002` | PASS |
| F-017 | VF-016 | VS-026 | `T-MISO` | PASS |
| F-018 | VF-017 | VS-027, VS-028 | `T-MODES` | PASS |
| F-019 | VF-018 | VS-029 | `T-MODES`; `FP-019` (bounded) | PASS |
| F-020 | VF-019 | VS-030, VS-031, VS-067 | `T-MISO`, `T-BP` | PASS |
| F-021 | VF-020 | VS-032, VS-033 | `T-MISO`, `T-LOOP-LATCH` | PASS |
| F-022 | VF-021 | VS-034..VS-038, VS-067 | `T-BURST`, `T-EMPTY`, `T-CSHOLD`, `T-BP`; `FP-003` (bounded), `FP-004` | PASS |
| F-023 | VF-022 | VS-039 | `T-CSHOLD`; `FP-015` (bounded) | PASS |
| F-024 | VF-023 | VS-040, VS-041, VS-064 | `T-DISABLE`, `T-BOUND` | PASS |
| F-025 | VF-024 | VS-035, VS-042 | `T-BURST`, `T-DISABLE` | PASS |
| F-026 | VF-014 | VS-021, VS-022, VS-033 | `T-LATCH`, `T-RAND-CFG`, `T-LOOP-LATCH`; `FP-012` | PASS |
| F-027 | VF-025 | VS-045 | `T-FIFO`; `FP-018` | PASS |
| F-028 | VF-026 | VS-046 | `T-FIFO`; `FP-005` | PASS |
| F-029 | VF-027 | VS-047 | `T-FIFO`; `FP-005` | PASS |
| F-030 | VF-028 | VS-048, VS-010 | `T-FIFO`, `T-RX10`; `FP-007` | PASS |
| F-031 | VF-029 | VS-049 | `T-FIFO`; `FP-006` | PASS |
| F-032 | VF-030 | VS-050, VS-051 | `T-DISABLE`, `T-START` | PASS |
| F-033 | VF-030 | VS-051 | `T-START` | PASS |
| F-034 | VF-031 | VS-053, VS-054, VS-066 | `T-W1C`, `T-BOUND` | PASS |
| F-035 | VF-032 | VS-055, VS-056, VS-057 | `T-THRESH`; `FP-009` | PASS |
| F-036 | VF-033 | VS-058 | `T-TXDONE`; `FP-007` | PASS |
| F-037 | VF-034 | VS-059 | `T-W1C`; `FP-007` | PASS |
| F-038 | VF-031, VF-035 | VS-053, VS-054, VS-061 | `T-W1C`, `T-BOUND`; `FP-008` | PASS |
| F-039 | VF-036 | VS-060, VS-063 | `T-MASK` | PASS |
| F-040 | VF-037 | VS-061, VS-062 | `T-TXDONE`, `T-IRQ`; `FP-013` | PASS |
| F-041 | VF-032 | VS-055, VS-057 | `T-THRESH`; `FP-009` | PASS |
| F-042 | VF-038 | VS-043, VS-044 | `T-START`, `T-STRUCT`; `FP-001`, `FP-014` | PASS |
| F-043 | VF-012 | VS-017, VS-018 | `T-DIV`; `FP-002` | PASS |
| F-044 | VF-039 | VS-052, VS-059 | `T-PUSHPOP`, `T-W1C`; `FP-005`, `FP-006`, `FP-018` | PASS |
| F-045 | VF-036 | VS-060 | `T-MASK` | PASS |
| F-046 | VF-006 | VS-008 | `T-APB`; `FP-016` | PASS |
| F-047 | VF-007 | VS-009, VS-010 | `T-RD-ACTIVE`, `T-RX10` | PASS |
| F-048 | VF-011 | VS-023 | `T-STRUCT`; lint/synth (section 7) | PASS |

---

<a id="vf-index"></a>
## 4. VF evidence index (VF-001..VF-039)

All 39 VFs are must-pass. Simulation evidence is the S8 full re-run (fixed
seeds); formal evidence is the S8 `rtlctl formal` re-run plus the hash-verified
per-property S6 log. The S8 XML contains exactly 38 directed tests, all PASS;
`evidence/traceability_audit.log` checks every name below.

| VF | Scenarios | Method | VLG evidence | Result |
|---|---|---|---|---|
| VF-001 | VS-001, VS-002, VS-011 | assertion + directed | `T-APB`; `FP-011` | PASS |
| VF-002 | VS-003 | directed | `T-APB`; `FP-016` | PASS |
| VF-003 | VS-004 | directed | `T-APB` | PASS |
| VF-004 | VS-005 | directed | `T-APB` | PASS |
| VF-005 | VS-006, VS-007, VS-066 | assertion + directed + random | `T-SIDE`, `T-RAND-APB`, `T-BOUND`; `FP-011` | PASS |
| VF-006 | VS-008 | directed | `T-APB`; `FP-016` | PASS |
| VF-007 | VS-009, VS-010 | random + directed | `T-RD-ACTIVE`, `T-RX10` | PASS |
| VF-008 | VS-001, VS-012, VS-013 | directed + formal | `T-RESET`; `FP-017` | PASS |
| VF-009 | VS-014, VS-015 | directed + formal | `T-RESET-FRAME`; `FP-010` | PASS |
| VF-010 | VS-016 | directed | `T-START` | PASS |
| VF-011 | VS-023 | analysis | `T-STRUCT`; `S8-LINT`, `S8-SYN2001` | PASS |
| VF-012 | VS-017, VS-018, VS-065 | directed + assertion | `T-DIV`, `T-BOUND`; `FP-002`, `FP-003` | PASS |
| VF-013 | VS-019 | directed + assertion | `T-MODES`; `FP-015` (bounded) | PASS |
| VF-014 | VS-020, VS-021, VS-022, VS-064, VS-065 | directed + random | `T-MODES`, `T-LATCH`, `T-RAND-CFG`, `T-BOUND`; `FP-012` | PASS |
| VF-015 | VS-024, VS-025 | directed + formal | `T-MODES`; `FP-001`, `FP-002` | PASS |
| VF-016 | VS-026 | directed + random | `T-MISO` | PASS |
| VF-017 | VS-027, VS-028 | directed + assertion | `T-MODES` | PASS |
| VF-018 | VS-029 | directed + assertion | `T-MODES`; `FP-019` (bounded) | PASS |
| VF-019 | VS-030, VS-031, VS-067 | directed + random | `T-MISO`, `T-BP` | PASS |
| VF-020 | VS-032, VS-033 | directed + random | `T-MISO`, `T-LOOP-LATCH` | PASS |
| VF-021 | VS-034..VS-038, VS-067 | directed + formal | `T-BURST`, `T-EMPTY`, `T-CSHOLD`, `T-BP`; `FP-003` (bounded), `FP-004` | PASS |
| VF-022 | VS-039 | assertion + directed | `T-CSHOLD`; `FP-015` (bounded) | PASS |
| VF-023 | VS-040, VS-041, VS-064 | directed + random | `T-DISABLE`, `T-BOUND` | PASS |
| VF-024 | VS-035, VS-042 | directed | `T-BURST`, `T-DISABLE` | PASS |
| VF-025 | VS-045 | directed + random | `T-FIFO`; `FP-018` | PASS |
| VF-026 | VS-046 | directed + formal | `T-FIFO`; `FP-005` | PASS |
| VF-027 | VS-047 | directed | `T-FIFO`; `FP-005` | PASS |
| VF-028 | VS-048, VS-010 | directed + random | `T-FIFO`, `T-RX10`; `FP-007` | PASS |
| VF-029 | VS-049 | directed + assertion | `T-FIFO`; `FP-006` | PASS |
| VF-030 | VS-050, VS-051 | directed | `T-DISABLE`, `T-START` | PASS |
| VF-031 | VS-053, VS-054, VS-066 | directed + formal | `T-W1C`, `T-BOUND`; `FP-008` | PASS |
| VF-032 | VS-055, VS-056, VS-057 | directed + formal | `T-THRESH`; `FP-009` | PASS |
| VF-033 | VS-058 | assertion + directed | `T-TXDONE`; `FP-007` | PASS |
| VF-034 | VS-059 | directed + assertion | `T-W1C`; `FP-007` | PASS |
| VF-035 | VS-054, VS-061 | formal + directed | `T-BOUND`, `T-TXDONE`; `FP-008` | PASS |
| VF-036 | VS-060, VS-063 | directed | `T-MASK` | PASS |
| VF-037 | VS-061, VS-062 | assertion + formal | `T-TXDONE`, `T-IRQ`; `FP-013` | PASS |
| VF-038 | VS-043, VS-044 | directed + analysis | `T-START`, `T-STRUCT`; `FP-001`, `FP-014` | PASS |
| VF-039 | VS-052, VS-059 | formal + directed | `T-PUSHPOP`, `T-W1C`; `FP-005`, `FP-006`, `FP-018` | PASS |

The eight targeted coverage tests (`test_cov_*`) and `test_random_miso_bursts`
also ran in the same 38-test directed suite; they close VC/CX bins rather than a
specific VF row.

---

<a id="hard-gates"></a>
## 5. Hard gate evidence (HG-001..HG-012)

| HG | Criterion | Result | Evidence |
|---|---|---|---|
| HG-001 | 0 regression failures/timeouts/unwaived skips | PASS | `S8-SM` 70/70; `S8-FL` 638/638; zero failure markers in all S8 logs |
| HG-002 | 0 assertion failures | PASS | 0 `AssertionError`/FAIL/TIMEOUT markers; monitor/scoreboard on every transaction; `S8-FR` 24/24 |
| HG-003 | Lint 0 errors, warnings triaged | PASS | `S8-LINT`: exit 0, 0 errors, 0 warnings; 4 documented local pragmas |
| HG-004 | Synthesis no latch/multi-driver/undriven | PASS | `S8-SYN`, `S8-SYN2001`: `check` 0 problems; 385 FF / 1712 cells |
| HG-005 | 19/19 formal proven or approved bounded | PASS with re-accept | `S8-FR` 24/24; FP-003 40/72, FP-015 24, FP-019 20/40 `bmc` |
| HG-006 | 217/217 functional, 104/104 cross accounting | PASS | `S8-FD`: 217/217, 102/104 + 2 approved CX-004 |
| HG-007 | Line >= 95%, toggle >= 85% | PASS | `S8-CV`: line 99.0% (103/104), toggle 92.1% (1601/1738) |
| HG-008 | Every must-pass VF/F has evidence | PASS | sections 3-4; `traceability_audit.log` 48/48 F, 39/39 VF |
| HG-009 | Gate order and no blockers | PASS | `gates.yaml`; `rtlctl status` q=0 b=0; ACCEPT pending |
| HG-010 | Oracle/model health | PASS | `evidence/model_selftest.log`: `SPI_MASTER S1 model self-test: PASS`; `model.py` byte-identical `7f81575c…`; transactional limits documented |
| HG-011 | Fixed seeds and reproduction | PASS | `seeds_smoke.txt` 1-10, `seeds_full.txt` 1001-1120; S8 re-ran both |
| HG-012 | Waiver approval, no wholesale waiver | PASS with metadata gap | section 12; no new VLG waiver; expiry field absent (GAP-WAIVER-01) |

---

<a id="regression"></a>
## 6. Regression evidence

Commands:

```bash
scripts/tb_make.sh SPI_MASTER_VLG smoke DUT=vlg \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/sim_smoke \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/artifacts
scripts/tb_make.sh SPI_MASTER_VLG full DUT=vlg \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/sim_full \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/artifacts
```

| Tier | Seeds | Test executions | Pass | Fail | Timeout | Skip | Log |
|---|---:|---:|---:|---:|---:|---:|---|
| smoke | 1-10 | 70 | 70 | 0 | 0 | 0 | `S8-SM` |
| full directed | 1 | 38 | 38 | 0 | 0 | 0 | `S8-FD` |
| full random | 1001-1120 | 600 | 600 | 0 | 0 | 0 | `S8-FS` |
| full combined | 1 + 1001-1120 | 638 | 638 | 0 | 0 | 0 | `S8-FL` |

Exact signatures:

- `SMOKE: PASS (all seeds in seeds_smoke.txt)`; every seed
  `TESTS=7 PASS=7 FAIL=0 SKIP=0`.
- `FULL DIRECTED: PASS`; `TESTS=38 PASS=38 FAIL=0 SKIP=0`.
- `FULL SEEDS: PASS (120 seed(s))`; every seed
  `TESTS=5 PASS=5 FAIL=0 SKIP=0`.
- `FULL: PASS (directed suite + seeds)`.

S7 baseline was already 0 failures; `S7_debug/failures.yaml` is empty and no
patch exists. S8 re-ran the same fixed lists and observed no new failure,
timeout, skip, or X/unknown mismatch.

---

<a id="reproduction"></a>
## 7. Reproduction

### 7.1 Tool versions (`evidence/toolcheck.log`)

| Tool | Version | Path |
|---|---|---|
| Verilator (signoff simulator) | 5.055 devel rev v5.054-573-g822dc1e5a (mod) | `/data/opencode/tools/oss-cad-suite/bin/verilator` |
| Icarus Verilog (compatibility) | 12.0 (stable) | `/usr/bin/iverilog` |
| Yosys | 0.71+218 (git sha1 6291ebf7e) | `/data/opencode/tools/oss-cad-suite/bin/yosys` |
| SBY | v0.71-7-gb21f778 | `/data/opencode/tools/oss-cad-suite/bin/sby` |
| cocotb | 2.1.0 | `.venv` (Python 3.12.12 for cocotb runs) |
| Python (rtlctl) | 3.12.3 | `/usr/bin/python3` |
| GNU Make | 4.3 | `/usr/bin/make` |

### 7.2 Exact S8 commands

```bash
# Regression (S8-owned results and artifacts)
scripts/tb_make.sh SPI_MASTER_VLG smoke DUT=vlg RESULTS_DIR=<S8>/sim_smoke ARTIFACTS_DIR=<S8>/artifacts
scripts/tb_make.sh SPI_MASTER_VLG full  DUT=vlg RESULTS_DIR=<S8>/sim_full  ARTIFACTS_DIR=<S8>/artifacts

# Functional/cross coverage + line/toggle
scripts/tb_make.sh SPI_MASTER_VLG coverage DUT=vlg RESULTS_DIR=<S8>/coverage

# Static and formal
python3 -m rtlctl lint SPI_MASTER_VLG
python3 -m rtlctl synth SPI_MASTER_VLG --top spi_master_top
python3 -m rtlctl formal SPI_MASTER_VLG

# Strict Verilog-2001 synthesis (no -sv), via the formal Makefile's yosys path
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal --eval='v2001: ; <yosys> -p "read_verilog <five .v>; synth -top spi_master_top; check; stat"' v2001

# Icarus compatibility: one directed test, S8-owned build/results
scripts/tb_make.sh SPI_MASTER_VLG sim SIM=icarus ICARUS_BIN_DIR=/usr/bin EXTRA_ARGS= \
  DUT=vlg SIM_BUILD=<S8>/sim_build_icarus \
  COCOTB_RESULTS_FILE=<S8>/icarus_directed.xml \
  MODULE=test_spi_smoke COCOTB_TEST_FILTER=test_reset_values_and_apb_registers
iverilog -g2001 -o /tmp/opencode/spi_master_top_vlg_s8.out -s spi_master_top <five .v>

# Equivalence comparator and formal harness copy check
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal compare
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal -f sync.mk verify-copies

# Hash and traceability audits
python3 -m unittest discover -s <S8> -p 'audit_hashes_test.py' -v
python3 -m unittest discover -s <S8> -p 'audit_traceability_test.py' -v

# Model self-test (S1 oracle)
python3 -m unittest discover -s <S8> -p 'model_selftest_test.py' -v

# Delivery build + delivery-tree smoke
python3 -m unittest discover -s <S8> -p 'build_delivery_test.py' -v
python3 -m unittest discover -s <S8> -p 'deliver_smoke_test.py' -v
```

Reproduce one seed/test:

```bash
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/sim run TEST=<test> SEED=<seed>
```

Seed files: `seeds_smoke.txt` = 1-10; `seeds_full.txt` = 1001-1120. Never
reorder, replace, or reduce them.

---

<a id="lint"></a>
## 8. Static checks

### 8.1 Lint

Command: `python3 -m rtlctl lint SPI_MASTER_VLG`; log `S8-LINT`.
Result: `status: pass (exit 0)`; Verilator 5.055 reports **0 errors and 0
warnings**. The four inherited local pragmas and reasons are documented in
S5V-A4 / `port_diff.md` §6.1; there is no global `-Wno`.

### 8.2 <a id="synthesis"></a>Synthesis

Command: `python3 -m rtlctl synth SPI_MASTER_VLG --top spi_master_top`; log
`S8-SYN`. Result: `status: pass (exit 0)`.

- Yosys `CHECK`: **0 problems** (no latch, multi-driver, undriven net, or
  combinational loop). The `rtlctl` log contains one explicit `check` pass;
  the strict no-`-sv` run reports 0 problems at each of its checks.
- 1712 design cells; 385 flip-flops: 337 `$_DFFE_PN0P_`, 45 `$_DFF_PN0_`,
  3 `$_DFF_PN1_`; 5 submodules (one apb_regs, one engine, two fifo, one
  reset_sync).
- One unique warning (2 total): the two 16x8 FIFO arrays map from `mem` to
  registers. This is the planned flop FIFO and matches the SV baseline.
- 385 FF is within the S2 500-FF ceiling.

Strict Verilog-2001 check: `rtlctl synth` always passes `-sv` to
`read_verilog`, so S8 additionally ran Yosys `read_verilog` without `-sv`
(`S8-SYN2001`): 0 problems, 1712 cells / 385 FF. Icarus `-g2001` compile also
passes (section 11).

SV baseline re-run for parity (`evidence/synth_sv_baseline.log`): 1712 cells,
337+45+3 = 385 FF, 0 problems — identical to VLG.

### 8.3 CDC/RDC and structure

Single `PCLK` domain; `spi_sclk` is a generated data output and is never used
as a clock. The only reset-crossing structure is the two-flop `spi_reset_sync`
(async assert, sync deassert). No data CDC and no asynchronous FIFO. The
structural test (`T-STRUCT`) reads the selected `RTL_DIR` with `RTL_EXT=v` and
checks exactly five `.v` files, one `spi_cs_n` output, PCLK-only sequential
blocks, and no `spi_sclk` clocking.

Source scan: no `always_ff`, `always_comb`, `always_latch`, `logic`, `typedef`,
`enum`, `package`, `interface`, `class`, `$clog2`, `$bits`, `$size`, `initial`,
`force/release`, `wait` statement, or SVA in the five `.v` files (the only
`wait` matches are the word in comments). All 12 sequential blocks use
`posedge PCLK` with `negedge rst_sync_n` or `negedge PRESETn`.

---

<a id="coverage"></a>
## 9. Coverage

### 9.1 Functional and cross

Commands: the S8 full directed suite emits the in-process summary; the S8
coverage target re-runs the same directed suite with coverage instrumentation.

- `S8-FD`: `functional: 217/217 bins hit`, `cross: 102/104 bins hit`,
  `unknown: 0`, `MISSING CX-004: rx_full0_discard, rx_full1_push`.
- `evidence/coverage/coverage/coverage.log`: same summary, `TESTS=38 PASS=38`.
- Model re-counted from `coverage.yaml`: 33 functional coverpoints / 217 bins,
  11 cross coverpoints / 104 bins, 4 analysis checks.

| Metric | Result | Accounting |
|---|---|---|
| Functional bins | 217/217 | closed |
| Cross bins | 102/104 | + 2 approved CX-004 = 104/104 |
| Unwaived functional holes | 0 | — |
| Unwaived cross holes | 0 | — |
| Unknown | 0 | — |

The coverage summary is emitted by the 38-test directed suite; the 120 random
seed processes are separate simulator processes and are not aggregated
(OBS-03). The directed suite alone closes all bins, so closure is unaffected.

### 9.2 <a id="coverage-holes"></a>Coverage holes and waivers

| Hole | Size | Disposition | Evidence |
|---|---|---|---|
| `CX-004/rx_full0_discard` | 1 cross bin | Approved waiver CW-PROP-001; logically impossible under F-030 + pre-cycle FIFO qualification | `SPI_MASTER/S6_tb/coverage_waivers_proposed.md`; `S8-FD` MISSING line |
| `CX-004/rx_full1_push` | 1 cross bin | Approved waiver CW-PROP-002; same rationale | same |
| `spi_engine.v` illegal-state default branch | 1 line | Unreachable from reset; FP-001 + recovery companion. W-COV-002 covers line/toggle only if synthesis optimizes the branch; it did not, and the 95% line gate is met, so no line waiver is claimed. | `S8-CV`; `FP-001-recovery.log` |

There is **no unwaived functional or cross hole**. The two CX-004 bins remain
registered in `coverage.yaml`; they were not deleted.

### 9.3 <a id="code-coverage"></a>Code coverage

Command: `scripts/tb_make.sh SPI_MASTER_VLG coverage DUT=vlg RESULTS_DIR=<S8>/coverage`; log
`S8-CV`.

| Scope | Line | Toggle |
|---|---:|---:|
| **Overall** | **99.0% (103/104)** | **92.1% (1601/1738)** |
| `spi_apb_regs` | 100.0% (28/28) | 88.3% (505/572) |
| `spi_engine` | 98.5% (64/65) | 100.0% (338/338) |
| `spi_fifo` | 100.0% (8/8) | 100.0% (350/350) |
| `spi_master_top` | — (in total) | 85.0% (398/468) |
| `spi_reset_sync` | 100.0% (3/3) | 100.0% (10/10) |

HG-007 targets (line >= 95%, toggle >= 85%) are met. Branch/expression coverage
is `0/0` (not instrumented), report-only per Q-S4-5. The source list used by
the coverage build is recorded in
`evidence/profile_vlg_sources_s8_coverage.txt` (five `.v` files, no `-sv`,
`--coverage-line --coverage-toggle`).

---

<a id="formal"></a>
## 10. Formal evidence

Command: `python3 -m rtlctl formal SPI_MASTER_VLG`; log `S8-FR`.
Result: **24/24 sby runs pass** on the Verilog-2001 DUT. The 19 must-pass
properties are FP-001..FP-019; the 5 extra runs are the FP-001 illegal-state
recovery companion and the DIV=1 second runs of FP-002/FP-003/FP-012/FP-019.

Harness integrity re-checked in S8:

- `make -f sync.mk verify-copies` → `PASS (24 sby, 5 gen, 24 wrappers)`.
  The 24 wrappers are byte-identical to `SPI_MASTER`; the `.sby` files differ
  only in the DUT extension; the `gen_*.ys` files differ only in the DUT read
  line.
- Zero `assume` statements in any wrapper or `.sby`.
- Every proof reads the five `.v` files from `SPI_MASTER_VLG/S5_rtl/rtl/core`.

| Property | Requirements | Mode | Depth | S8 |
|---|---|---|---:|---|
| FP-001 | F-016, F-042 | prove / k-induction | 12 | PASS |
| FP-001-recovery | F-016, F-042 | prove / k-induction | 6 | PASS |
| FP-002 | F-016, F-043 | prove / k-induction | 40 / 72 | PASS |
| FP-003 | F-013, F-022 | **bmc** | **40 / 72** | PASS |
| FP-004 | F-022, F-023 | prove / k-induction | 10 | PASS |
| FP-005 | F-028, F-029, F-044 | prove / k-induction | 20 | PASS |
| FP-006 | F-031, F-044 | prove / k-induction | 14 | PASS |
| FP-007 | F-030, F-036, F-037 | prove / k-induction | 20 | PASS |
| FP-008 | F-038 | prove / k-induction | 10 | PASS |
| FP-009 | F-035, F-041 | prove / k-induction | 20 | PASS |
| FP-010 | F-010 | prove / k-induction | 24 | PASS |
| FP-011 | F-002, F-003, F-006 | prove / k-induction | 6 | PASS |
| FP-012 | F-015, F-026 | prove / k-induction | 24 / 40 | PASS |
| FP-013 | F-040 | prove / k-induction | 6 | PASS |
| FP-014 | F-011, F-042 | prove / k-induction | 12 | PASS |
| FP-015 | F-014, F-023 | **bmc** | **24** | PASS |
| FP-016 | F-004, F-046 | prove / k-induction | 6 | PASS |
| FP-017 | F-009 | prove / k-induction | 8 | PASS |
| FP-018 | F-027, F-044 | prove / k-induction | 8 | PASS |
| FP-019 | F-019 | **bmc** | **20 / 40** | PASS |

Per-property S6 logs (`FP-001.log` … `FP-019_div1.log`, hash-verified) record
the same modes and depths; the S8 rerun reproduces the pass/fail result. The
bounded properties use the `fallback` documented inside `formal.yaml`; the SV
baseline ran the identical set (`SPI_MASTER/S6_tb/formal/formal_summary.log`,
24/24). No new VLG downgrade is introduced, but ACCEPT must re-accept the
bounded result (GAP-FORMAL-01).

---

<a id="equivalence"></a>
## 11. SV-vs-VLG equivalence (raw-log verification)

`EQ` is the S6 claim. S8 re-read the raw logs and re-ran the comparator
(`evidence/equivalence_compare.log`).

| Item | Raw evidence | Result |
|---|---|---|
| VLG full | `S6_tb/sim/results/full.log`: `FULL DIRECTED: PASS`, `FULL SEEDS: PASS (120 seed(s))`, `FULL: PASS` | 638/638 |
| SV full | `S6_tb/sim/results/dut_sv_full/full.log`: same signatures | 638/638 |
| VLG smoke | `S6_tb/sim/results/smoke.log`: 10× `TESTS=7 PASS=7`, `SMOKE: PASS` | 70/70 |
| SV smoke | `S6_tb/sim/results/dut_sv/smoke.log`: same | 70/70 |
| Directed coverage | `S6-FD` and `S6-SVFD`: identical `functional 217/217`, `cross 102/104`, same two CX-004 missing bins | identical |
| Per-test comparator | `directed: vlg=38 sv=38`; `full-random: vlg=600 sv=600 seeds=120/120`; `smoke: vlg=70 sv=70`; `RESULT: PASS` | PASS |
| Formal | 24/24 on both DUTs, same property/depth set | identical |
| Structure | 1712 cells / 385 FF on both (S8 `synth_sv_baseline.log` and `synth.log`) | identical |
| Divergences | 0 divergent test keys/statuses; `EQ` §8: none | PASS |

**Not compared** (`EQ` §7): no simultaneous SV/VLG VCD/FST diff and no
cycle-by-cycle lockstep transaction trace. Each run is checked by the shared
monitor, S1-model scoreboard, and pin-level SPI slave/checker. Do not describe
this as cycle-by-cycle waveform equivalence.

---

<a id="icarus"></a>
## 12. Icarus compatibility

### 12.1 Directed smoke under Icarus

Command (S8-owned build and results):

```bash
scripts/tb_make.sh SPI_MASTER_VLG sim SIM=icarus ICARUS_BIN_DIR=/usr/bin EXTRA_ARGS= \
  DUT=vlg SIM_BUILD=<S8>/sim_build_icarus COCOTB_RESULTS_FILE=<S8>/icarus_directed.xml \
  MODULE=test_spi_smoke COCOTB_TEST_FILTER=test_reset_values_and_apb_registers
```

Log: `evidence/icarus_smoke.log`. Result: **PASS**. Icarus Verilog 12.0
compiled the five `.v` files and cocotb ran
`test_reset_values_and_apb_registers` (VS-001/002/003/004/005/011) to
`TESTS=1 PASS=1 FAIL=0 SKIP=0`.

Tool caveat: cocotb's Icarus makefile compiles with `-g2012` (visible in the log
command line), not `-g2001`. The strict Verilog-2001 claim therefore does not
rest on this run.

### 12.2 Strict `-g2001` compile

Command: `iverilog -g2001 -o /tmp/opencode/spi_master_top_vlg_s8.out -s spi_master_top <five .v>`;
log `evidence/icarus_g2001_compile.log`. Result: exit 0, empty log (no errors
or warnings). Icarus version recorded in `evidence/iverilog_version.log`
(12.0 stable).

This closes the S7 RR-08 / S4 R-009 compatibility item for this port; Verilator
remains the signoff simulator and no must-pass result depends on Icarus.

---

<a id="waivers"></a>
## 13. Waivers

| ID | Scope | Owner | Rationale | Approval | Review point |
|---|---|---|---|---|---|
| W-001 | Mid-burst CPOL/MODE change while `spi_cs_n` low | G3 reviewer; risk owner software integration + verif-planner | G2-R2 declares it an unsupported software use case; MODE/CPOL/LOOPBACK only while `BUSY=0` | `G3 reviewer`, 2026-12-09T11:00Z | G3; re-check at ACCEPT |
| W-COV-001 | `CX-001` bin `mode_change_during_burst_cpol_flip` | G3 reviewer | Same unsupported-case rationale; all other CX-001 bins mandatory and hit | `G3 reviewer`, 2026-12-09T11:00Z | G3; re-check at ACCEPT |
| W-COV-002 | Illegal-state `2'b11` line/toggle only if optimized | G3 reviewer | Encoding unreachable from reset; FP-001/recovery is the safety evidence | `G3 reviewer`, 2026-12-09T11:00Z | G3; re-check at ACCEPT |
| CX-004/rx_full0_discard (CW-PROP-001) | RX not full at completion + discard | verif-planner; approved by G3/ACCEPT reviewer | F-030 requires a push when pre-cycle RX is not full; discard only exists at full | 2026-12-10 | G3/ACCEPT |
| CX-004/rx_full1_push (CW-PROP-002) | RX full at completion + push | verif-planner; approved by G3/ACCEPT reviewer | Pre-cycle occupancy rejects the push when full, even with a same-cycle read | 2026-12-10 | G3/ACCEPT |

No new VLG waiver exists. No must-pass `VF-xxx` or `F-xxx` is waived
wholesale. The two CX-004 bins remain registered; the other two CX-004 bins are
hit. GAP-WAIVER-01: the records have no explicit `expiry` field; ACCEPT is the
revalidation point and must confirm/set it.

---

<a id="residual-risk"></a>
## 14. Residual risks and gaps

### 14.1 Signoff residual risks R-001..R-009

| ID | Risk | Impact | Mitigation / disposition |
|---|---|---|---|
| R-001 | Mid-burst CPOL/MODE unsupported | Slave may see a protocol violation if software violates `BUSY=0` | G2-R2; W-001/W-COV-001; idle-time mode tests; ACCEPT revalidation |
| R-002 | S1 model not cycle-accurate for CS_HOLD | Model-based CS_HOLD comparison could false-fail or hide a CS bug | Waveform checker/F-023; model only at transaction boundaries; FP-003/004/015 |
| R-003 | Formal DIV abstraction (0/1) | Bug only at large DIV could escape formal | VS-017/VS-018 sweep 0,1,3,15,255,65535; one full DIV=65535 frame in full |
| R-004 | DIV=65535 full frame only in full | Smoke may miss end-of-frame max-divider bug | Full regression includes one complete frame |
| R-005 | External MISO timing is a system constraint | Board delay/clock-to-out not modeled; real board may violate DIV=0 | Spec requires slave to meet the window; software increases DIV |
| R-006 | 4-core/3 GB pressure | Timeouts/OOM | 4 workers max; formal serial; no timeout observed |
| R-007 | Illegal-state branch may be optimized | Simulation cannot toggle `2'b11` if optimized | FP-001 + recovery; W-COV-002; branch was not optimized |
| R-008 | S1 model same-cycle API ordering | TB could predict an ordering the model does not define | FP-008/VS-054 define the RTL ordering |
| R-009 | Icarus is compatibility-only | Tool-specific difference not fully characterized | Verilator signoff; Icarus directed smoke + `-g2001` compile reported, not used as must-pass evidence |

### 14.2 S7 carried items RR-01..RR-08

| RR | Item | S8 disposition |
|---|---|---|
| RR-01 | CX-004 x2 waivers | Approved, 104/104 accounting; not holes |
| RR-02 | FP-003/FP-015/FP-019 bounded | Cited as `bmc` at exact depths; GAP-FORMAL-01 |
| RR-03 | No side-by-side VCD/lockstep diff | Stated in `EQ` §7 and here; no waveform-equivalence claim |
| RR-04 | No VLG line/toggle coverage | Closed in S8: 99.0% / 92.1% |
| RR-05 | Copied TB is not a shared library | TB hashes re-verified; future SPI_MASTER TB fixes need explicit propagation |
| RR-06 | DUT profile correctness | S8 runs used `DUT=vlg`; source lists recorded in `profile_vlg_sources_s8*.txt` |
| RR-07 | External MISO timing | System-integration constraint, out of block scope |
| RR-08 | Icarus wrapper/version | Used `/usr/bin/iverilog` 12.0 explicitly for the Icarus smoke; strict `-g2001` compile PASS |

Additional port-specific risks: R-VLG-01 (copy-based TB maintenance) and
R-VLG-02 (no cross-DUT waveform diff), see `signoff.md` §12.1.

### 14.3 Gaps and observations

| ID | Type | Finding | Impact / disposition |
|---|---|---|---|
| GAP-DOC-01 | Documentation | The inherited vplan names per-scenario `VS-*.log` paths from `SPI_MASTER`; 74 of 87 plan evidence strings do not exist on disk. | No missing verification: scenarios are named cocotb tests in `S8-FD`; this index supplies the concrete VLG test name. Accepted as vplan doc drift at `SPI_MASTER` ACCEPT; ACCEPT should note the same for VLG. |
| GAP-DOC-02 | Documentation | 12 per-domain `assertions_*.log` names are not materialized. | S6 uses cocotb assertions/monitor checks; zero assertion failures were scanned in S8 logs, and formal covers the control invariants. |
| GAP-WAIVER-01 | Waiver metadata | Inherited waiver records have no explicit `expiry` field. | Review point is G3/ACCEPT; approvals exist. ACCEPT must confirm/set expiry. |
| GAP-FORMAL-01 | Formal plan | FP-003 (40/72), FP-015 (24), FP-019 (20/40) are `bmc` per the `formal.yaml` fallback, not unbounded induction. | Same modes/depths as the signed-off SV baseline. ACCEPT must explicitly re-accept the bounded result. |
| GAP-EQ-01 | Equivalence basis | `task.yaml` DoD says "waveform comparison"; S6 performed per-DUT pin-level waveform checks and a per-test/coverage comparator, but no simultaneous SV+VLG VCD/FST diff or lockstep trace. | No divergence observed on the matched basis; the limit is explicit in `equivalence.md` §7 and S7 RR-03. ACCEPT should accept the documented comparison basis or request a separate cross-DUT waveform run. |
| OBS-01 | Tool | `rtlctl synth` passes `-sv` to `read_verilog`. | Strict Verilog-2001 parse independently proven by S5 evidence (hash-verified), the S8 no-`-sv` Yosys run, and Icarus `-g2001`. |
| OBS-02 | Tool | cocotb's Icarus makefile compiles with `-g2012`. | The Icarus smoke is a compatibility check only; the strict `-g2001` compile is separate evidence. |
| OBS-03 | Coverage provenance | Coverage summary is emitted by the directed suite; random seed processes are not aggregated. | Directed suite alone reaches 217/217 and 102/104 + 2 waivers; closure unaffected. |
| OBS-04 | Language metadata | `task.yaml` has no `doc_language`; S0-S7 artifacts are English. | This S8 report/evidence are English, with a Chinese acceptance section, matching the existing task artifacts. |
| OBS-05 | Cosmetic | `coverage_line_toggle.txt` header comments list `.sv` file names (heredoc in the inherited Makefile); the report itself is from the VLG build. | Name-only comment; source list proven by `profile_vlg_sources_s8_coverage.txt`. |

---

<a id="delivery"></a>
## 15. Delivery view

`deliver/SPI_MASTER_VLG/`:

| Path | Content |
|---|---|
| `rtl/` | Five `.v` convenience copies |
| `tb/` | cocotb package, `Makefile`, `seeds_smoke.txt`, `seeds_full.txt`, `summarize.py` |
| `S5_rtl/rtl/core/` | Byte-identical runnable RTL source tree |
| `S6_tb/tb/`, `S6_tb/sim/` | Byte-identical runnable TB tree (default `DUT=vlg`) |
| `S1_spec/model.py` | Scoreboard oracle |
| `regmap.yaml` | Frozen register map |
| `README.md` | Quickstart, integration notes, derived-port caveat, inherited gates |
| `SHA256SUMS` | 41 file hashes |

Verification:

- `evidence/build_delivery.log`: 40 files copied, each source hash ==
  destination hash; `SHA256SUMS` written and re-verified; no stray
  `__pycache__`.
- `evidence/deliver_smoke.log`: `make -C deliver/SPI_MASTER_VLG/S6_tb/sim smoke`
  → 70/70 PASS in the delivery tree (results/build redirected to `/tmp`).

---

## 16. ACCEPT handoff

The S8 evidence is ready for human review. The agent has **not** run
`rtlctl gate`; ACCEPT stays pending. Next commands:

```bash
# 1) gate-reviewer/orchestrator: deterministic ACCEPT review report
python3 -m rtlctl review SPI_MASTER_VLG ACCEPT

# 2) human: approve ACCEPT with the review report
python3 -m rtlctl gate SPI_MASTER_VLG ACCEPT --by "<human reviewer>" \
  --review-report reviews/ACCEPT-review.md
```

If the ACCEPT reviewer wants the documentation gaps resolved in the source
artifacts, those changes belong to the S4 verif-planner owner (new G3-reviewed
revision) or the TB owner, not to S8. They do not change the delivered RTL or
the verification result.
