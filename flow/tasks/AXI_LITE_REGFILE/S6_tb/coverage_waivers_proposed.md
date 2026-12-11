# AXI_LITE_REGFILE coverage waiver proposals (S6 Phase 2)

| Field | Value |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S6_tb` |
| Owner | `tb-engineer` |
| Status | **proposed, not approved** |
| Review point | G3 / ACCEPT (human) |
| S6 open question | `S6-OQ1` (kept open) |

This document records coverage observations; it is not a waiver approval. The
approved S4 files (`coverage.yaml`, `vplan.yaml`, `signoff.yaml`) are not
modified.

## W-001: VC-029 `sync_latency_2_samples`

| Field | Value |
|---|---|
| Coverpoint | `VC-029` (VF-026, F-051) |
| Bin | `sync_latency_2_samples` |
| Observed status | not hit; unreachable with the implemented structure |
| Alternative bin | `sync_latency_3_samples` is hit by VS-035, VS-036 and VS-034 |
| Owner | `tb-engineer` |
| Review point | G3 / ACCEPT (human) |

### Rationale tied to F-051 and the S1 model

F-051 requires the chain `irq_src_i -> ff1 -> ff2`, with the edge detect on the
second stage: `irq_rising = ff2 & ~ff2_q`. For an already-armed bit, a raw high
level produces:

1. edge 1: `ff1 <= 1`, `ff2 <= 0`, `ff2_q <= 0`, no rising;
2. edge 2: `ff1 <= 1`, `ff2 <= 1`, `ff2_q <= 0`, no rising;
3. edge 3: `ff2_q <= 1`; the edge detect sees `ff2=1` and `ff2_q=0`, so
   `IRQ_STATUS` sets.

The minimum raw-high to status-set latency is therefore three aclk edges, and
the status is visible in the fourth cycle. A two-sample bin would require the
edge detect on `ff1` (or before the second synchronizer stage), which F-051
explicitly forbids. The S1 model `RegFileModel.sample_irq_src()` implements the
same `sync_ff1 -> sync_ff2 -> sync_q` shift and detects `sync_ff2 & ~sync_q`;
the 3-edge result is the model's architectural definition, not an RTL
observation that could change with more seeds.

The timing table in spec §5 describes "raw high to status set about 2-3 aclk
cycles"; three is inside that range. The bin name encodes a two-sample variant
that the approved 2FF + second-stage edge-detect structure cannot produce.

### Evidence

- Directed VS-035 (`sim/results/VS-035.log`): measured low-then-high set
  latency 3; `sync_latency_3_samples` hit.
- Directed VS-036 and random VS-034: arming/edge-detect behaviour at 3 edges.
- Full-tier merged functional coverage: `VC-029` hit 3/3 bins except
  `sync_latency_2_samples`; full counts 153/154.
- S1 model self-test: `S1_spec/evidence/model_selftest.log` PASS.

### Impact and requested decision

- No functional or protocol gap: `sync_latency_3_samples` is hit and the 3-edge
  latency is consistent with F-051 and the S1 model.
- Proposal: mark `sync_latency_2_samples` unreachable for this approved
  structure, with this rationale and owner, rather than weaken `VC-029` or add
  a third synchronizer stage (forbidden by F-051/F-016).
- Approval is human-only. Until approved, S6-OQ1 remains open and the bin stays
  unhit.

## Cross coverage

The full-tier merged cross coverage is 102/102 bins. No cross-coverage waiver
is proposed.

## Code coverage

DUT-only Verilator line/toggle from the full tier: line 96.43% (54/56),
toggle 100.00% (1702/1702). The S4 targets (line >= 95%, toggle >= 85%) are met.
The two uncovered lines are the `default` branches of the read-mux and write
`unique case` statements in `reg_block.sv` (lines 119 and 193 in the annotated
file). They are exhaustive-case safety defaults, not functional holes; the
annotated report is preserved under `sim/results/coverage/annotated/`.
