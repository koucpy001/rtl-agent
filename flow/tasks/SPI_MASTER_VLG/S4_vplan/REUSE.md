# S4 vplan reuse record: SPI_MASTER_VLG

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S4_vplan` |
| Owner | `verif-planner` |
| Source task | `SPI_MASTER` |
| Source stage | `S4_vplan` (frozen, G3-approved) |
| Reuse mode | Byte-identical copy of the frozen plan; no re-planning |
| Record status | Ready for review; does not approve any gate |

## 1. Purpose

`SPI_MASTER_VLG` is a Verilog-2001 (IEEE 1364-2001) port of the signed-off
`SPI_MASTER` SystemVerilog implementation. The task reuses the frozen
`S1_spec`, `S2_arch`, `S3_microarch`, and `S4_vplan` artifacts; a second
verification plan is explicitly out of scope in `task.yaml`. The port must
pass the same must-pass scope as `SPI_MASTER`, not a weaker one.

## 2. G3 reference and approved scope

| Item | Value |
|---|---|
| Gate | `G3` on `SPI_MASTER/S4_vplan` |
| Status | `approved` |
| Approved by | `G3 reviewer` |
| Approved at | `2026-12-09T12:47:29+00:00` |
| Gate note | `SPI_MASTER-G3-20261209-01: verification plan accepted` |
| Approved manifest | `flow/tasks/SPI_MASTER/S4_vplan/manifest.yaml` v4 |
| Manifest sha256 | `ffdae8fc31a1fd53fdfb5d5335587ecce688cdfa2a26ba9f67fc0f31365511b6` |
| Review report | `flow/tasks/SPI_MASTER/reviews/G3-review.md` |
| Review sha256 | `1eee1454f96790d4c0691b15cf9aa0974dd9e6e4a737894b25a50def573a660f` |
| Dependency gate | `SPI_MASTER` ACCEPT approved by `SPI reviewer` at `2026-12-10T03:34:00+00:00` |

Approved plan baseline (all must-pass):

| Artifact | Scope |
|---|---|
| `vplan.yaml` | 39 verification features (`VF-001`..`VF-039`) covering all 48 `F-001`..`F-048`; 67 scenarios (`VS-001`..`VS-067`); `G2-R1`..`G2-R8` mapped |
| `coverage.yaml` | 33 functional coverpoints (217 functional bins), 11 cross coverpoints (104 cross bins), 4 analysis checks; line >= 95% and toggle >= 85% |
| `formal.yaml` | 19 formal properties (`FP-001`..`FP-019`) with assumptions, depths, covers, and the `DIV=0/1` bounded abstraction |
| `signoff.yaml` | 12 hard gates (`HG-001`..`HG-012`); smoke seeds 1-10; full seeds 1001-1120; evidence and residual-risk rules |

The G3 dispositions are recorded in
`flow/tasks/SPI_MASTER/S4_vplan/g3_disposition.md`:
`W-001` (mid-burst CPOL/MODE change is an unsupported case),
`W-COV-001` (mid-burst CPOL cross bin excluded), `W-COV-002` (illegal-state
line/toggle only if synthesis optimizes the `2'b11` branch), the formal
`DIV=0/1` abstraction (`Q-S4-3`), and branch coverage as report-only
(`Q-S4-5`). These waivers and abstractions are inherited unchanged.

## 3. Copied files and hashes

The source files were copied byte-for-byte with no text, path, ID, or metadata
edits.

| File | Source sha256 | Destination sha256 | Identical |
|---|---|---|---|
| `vplan.yaml` | `3dbf2d3ee8f595f2b68bd05269570a2458d2c59858000f00ac7231017445224d` | `3dbf2d3ee8f595f2b68bd05269570a2458d2c59858000f00ac7231017445224d` | yes |
| `coverage.yaml` | `9dcafb3ec25db9cc8ca887575eefa32d1adb1da73bee6d7319e3a0f43565b596` | `9dcafb3ec25db9cc8ca887575eefa32d1adb1da73bee6d7319e3a0f43565b596` | yes |
| `formal.yaml` | `42acba309dde157bd0365ad405f8b6908c950a5bad01ea21dfa41e493b8c467b` | `42acba309dde157bd0365ad405f8b6908c950a5bad01ea21dfa41e493b8c467b` | yes |
| `signoff.yaml` | `80f8874c5caa0e3867c862a3f62c5e5a712bbbdceb22e2b749c9a4a7556ae22c` | `80f8874c5caa0e3867c862a3f62c5e5a712bbbdceb22e2b749c9a4a7556ae22c` | yes |

Source paths:

- `flow/tasks/SPI_MASTER/S4_vplan/vplan.yaml`
- `flow/tasks/SPI_MASTER/S4_vplan/coverage.yaml`
- `flow/tasks/SPI_MASTER/S4_vplan/formal.yaml`
- `flow/tasks/SPI_MASTER/S4_vplan/signoff.yaml`

## 4. No VLG-specific vplan change

**No VLG-specific vplan change; same scenarios, seeds, scoreboard, coverage
bins, and formal targets.**

The inherited YAML bodies intentionally retain the `SPI_MASTER` block name and
repository-qualified evidence paths because they are the frozen G3 record.
During `SPI_MASTER_VLG` execution:

- the same `VF-xxx`, `VS-xxx`, `VC-xxx`, `CX-xxx`, and `FP-xxx` IDs are used;
- the same stimulus, expected results, pass/fail criteria, and scoreboard
  oracle boundaries apply;
- the same fixed seed lists apply (smoke 1-10, full 1001-1120);
- the same coverage bins, targets, waivers, and code-coverage thresholds apply;
- the same 19 formal properties, assumptions, depths, and cover traces apply;
- VLG run artifacts are written under `flow/tasks/SPI_MASTER_VLG/`, but the
  scenario/feature IDs and acceptance criteria do not change.

The copied plan text is not rewritten. The `SPI_MASTER` paths inside it are
provenance for the frozen baseline; they are not permission to skip a VLG run
or to substitute the SV results for VLG signoff evidence.

## 5. DUT selection

DUT selection is a TB build profile: `DUT=sv|vlg`.

- The profile switches only the RTL source list: the signed-off SystemVerilog
  sources for `DUT=sv`, the Verilog-2001 port for `DUT=vlg`.
- Test modules, drivers, monitors, scoreboard, assertions, seeds, coverage
  bins, formal properties, depths, and assumptions stay identical.
- One DUT is built and tested per run. SV and VLG are compared by results
  (transaction and waveform comparison across runs), not co-simulated in a
  single run.
- The formal harness uses the same property set and depth; the profile selects
  the Verilog source list for the `DUT=vlg` proof run. The property set,
  assumptions, and depth are unchanged.

The `DUT=sv|vlg` mechanism was resolved in
`flow/tasks/SPI_MASTER_VLG/S0_intake/manifest.yaml` (`Q-VLG-1`).

## 6. What would force a return to G3

Any of the following changes the frozen plan and requires a new G3 review
before implementation continues:

1. Adding, removing, or waiving a must-pass `VF-xxx` or `FP-xxx`, or changing
   any `must_pass` flag.
2. Changing a scenario's ID, stimulus, expected result, pass/fail criteria, or
   adding/removing a scenario.
3. Changing the smoke/full seed lists, regression tiers, hard gates, or
   evidence requirements in `signoff.yaml`.
4. Adding, removing, relaxing, or re-targeting a functional/cross coverpoint,
   analysis check, or code-coverage threshold.
5. Changing a formal property, assumption, depth, engine, harness
   abstraction, or downgrading a proof to a cover-only result.
6. Introducing a VLG-only waiver, a VLG-only exclusion, or accepting a
   VLG-vs-SV divergence without a plan update.
7. A spec, register-map, or microarchitecture change that affects verification
   behavior (this also reopens G1/G2).

Port-local implementation choices, source-file naming, and evidence directory
paths under `SPI_MASTER_VLG` do not require a G3 return as long as the items
above are unchanged.

## 7. Handoff notes

- **S5:** implement only the Verilog-2001 RTL; do not edit this plan.
- **S6:** implement the same TB against the `DUT=sv|vlg` profile; use the same
  scenario IDs and fixed seeds; preserve failure artifacts with the build
  profile, seed, and command.
- **S8:** cite this record and the `SPI_MASTER` G3/ACCEPT gate records; report
  VLG-vs-SV differences, inherited waivers (`W-001`, `W-COV-001`,
  `W-COV-002`), and residual risks (`R-001`, `R-003`) in the signoff report.
- This record is evidence of reuse, not a gate approval. `SPI_MASTER_VLG` G3
  remains a human decision.
