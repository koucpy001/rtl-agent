# Reuse record: SPI_MASTER_VLG S2 architecture

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S2_arch` |
| Owner | `arch-explorer` |
| Status | Ready for review |
| Source task/stage | `SPI_MASTER` / `S2_arch` (approved; frozen) |
| Source decision | Option A: single 8-bit frame engine + circular flop-based 16x8 FIFOs |
| Architecture change | None. This is a reuse-only stage for the Verilog-2001 port. |
| Interface/register-map change | None. The G1 contract of `SPI_MASTER` remains frozen. |

This stage does not repeat architecture exploration. It copies the approved
`SPI_MASTER` architecture and decision records for the Verilog-2001 port and
records the provenance and the conditions that would invalidate the reuse.

---

## 1. Source and provenance

The source artifacts are the frozen `SPI_MASTER` S2 records, which were produced
from the G1-approved specification and handed to the G2-approved
microarchitecture. `SPI_MASTER` reached ACCEPT on 2026-12-10, so the port is
derived from a signed-off implementation rather than a moving target.

| Source path | Copied path | SHA-256 | Byte-identical |
|---|---|---|---|
| `../../SPI_MASTER/S2_arch/architecture.md` | `architecture.md` | `71eb0049a563eedfd7414c3eb157dbd779cc9bd5276c26180555d02d1f12e0ee` | Yes (`cmp` equivalent, verified by re-hash) |
| `../../SPI_MASTER/S2_arch/decision.md` | `decision.md` | `6c4623ee599cce5f1e68aac6b12b428f13c889046d0e36f58350176dc4532968` | Yes (`cmp` equivalent, verified by re-hash) |

The copy was performed as a binary read/write of the source files; the source
and destination hashes match. Paths in this document and in `manifest.yaml` are
relative to this stage directory (`flow/tasks/SPI_MASTER_VLG/S2_arch/`).

The source `SHA-256` values also match the `outputs` recorded in
`../../SPI_MASTER/S2_arch/manifest.yaml` (v4, approved), so the copied files are
the approved revision, not a later edit.

Not copied: `perf_model.py` and `evidence/perf_model.log`. They remain
authoritative in `../../SPI_MASTER/S2_arch/`; this reuse stage runs no new
performance modelling. The numbers quoted by the frozen decision are inherited
unchanged.

---

## 2. Decision reference

The port inherits **Option A** from `decision.md` section 1:

- one 8-bit frame engine with one 8-bit TX and one 8-bit RX shift register;
- one 16-bit integer half-period counter that runs continuously across frame
  boundaries, so a CS-low burst has no per-frame bubble;
- two 16x8 circular flop-based FIFOs with 4-bit read/write pointers and a 5-bit
  exact level counter each;
- APB register file with combinational (`RX_DATA`/`STATUS`) reads, zero wait
  states, one `PCLK` domain, and async-assert/sync-deassert reset.

Rejected alternatives and revisit triggers remain as recorded in
`decision.md` sections 3 and 7. The performance/resource budget S3 must respect
is `decision.md` section 6.

**No VLG-specific architecture change; the port keeps the single 8-bit engine,
circular flop FIFO, and 16-bit half-period counter.**

The Verilog-2001 (IEEE 1364-2001) target does not require a structural change:
the selected architecture uses only registers, counters, combinational muxes,
and small FSMs, with no interfaces, memories, or multi-clock structures that
would behave differently under the Verilog-2001 subset.

---

## 3. What would force a return to G2

The reuse is valid only while the port preserves the approved microarchitecture.
Any of the following reopens G2 (or G1 where noted):

1. **Module boundary change.** Splitting, merging, or renaming the top-level or
   submodule boundaries relative to the `SPI_MASTER` microarchitecture, or
   changing which block owns the FIFOs, engine, or APB register file.
2. **Timing/architecture change.** A pipeline cut, a prefetch/holding register
   (Option C), a RAM-based FIFO, a changed FIFO depth, or a different
   half-period counter structure adopted to meet timing or area.
3. **Behavioral change.** A different same-cycle FIFO policy, frame-boundary
   scheduling, divider reload, interrupt priority, or reset treatment that
   departs from `decision.md` and the approved S3 microarchitecture.
4. **Clocking/reset change.** A second clock, a different reset scheme, or any
   CDC structure. This would also conflict with the frozen G1 contract.
5. **Interface or register-map change.** Any port, register, field, or access
   semantics change. This returns to G1, not only G2.
6. **A port-induced behavior difference.** If the Verilog-2001 implementation
   cannot reproduce the SV behavior, or equivalence/waveform comparison shows
   an unexplained divergence that requires a structural fix, stop and raise it
   at G2 before changing the architecture.

A pure language-level translation (SV constructs to Verilog-2001 equivalents,
same hierarchy, ports, widths, and cycle behavior) is explicitly **not** a G2
trigger.

---

## 4. Inputs and evidence

| Item | Path | Role |
|---|---|---|
| VLG task constraints | `../task.yaml` | Scope: reuse S1-S3 artifacts, port-only, no new features |
| Frozen architecture | `../../SPI_MASTER/S2_arch/architecture.md` | Copied verbatim; Option A comparison and S3 budget |
| Frozen decision | `../../SPI_MASTER/S2_arch/decision.md` | Copied verbatim; selected option and revisit triggers |
| Frozen specification | `../../SPI_MASTER/S1_spec/spec.md` | G1 contract F-001..F-048 used by the architecture |
| Source gates | `../../SPI_MASTER/gates.yaml` | G1/G2/G3/ACCEPT records for `SPI_MASTER` |
| Source S2 manifest | `../../SPI_MASTER/S2_arch/manifest.yaml` | Approved output hashes matched by the copies |

`SPI_MASTER` G2 record: `SPI_MASTER-G2-20261209-01`, approved by `G2-reviewer`
at `2026-12-09T09:21:02+00:00`, manifest SHA-256
`70212012ab2a7984c2db27df3afd0fc699dba784aaef344b78d80209911a4256`.

`SPI_MASTER` ACCEPT record: approved by `SPI reviewer` at
`2026-12-10T03:34:00+00:00`, satisfying the `depends_on: ACCEPT` precondition
in `../task.yaml`.

---

## 5. Scope guard

- No RTL is written in this stage.
- No new performance model, option comparison, or S3 budget is produced.
- No source file under `flow/tasks/SPI_MASTER/` is modified.
- No `rtlctl gate` command is run; this stage only reaches
  `ready_for_review`.
