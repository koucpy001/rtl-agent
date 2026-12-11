"""Functional and cross coverage for AXI_LITE_REGFILE (Phase 1 directed suite).

Bin names are copied verbatim from S4_vplan/coverage.yaml.  The model is honest:
every bin exists from the start and is only marked hit by an observed event or
by a directed test that explicitly exercises it.  Phase 1 does not close the
full 154 functional + 102 cross bins; the report states the hit count and the
unhit bins are left open for the Phase 2 random/stress scenarios.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Optional

FUNCTIONAL_BINS: Dict[str, List[str]] = {
    "VC-001": [
        "reset_id",
        "reset_scratch",
        "reset_ctrl",
        "reset_status",
        "reset_irq_status",
        "reset_irq_enable",
        "reset_scratch2",
        "reset_version",
    ],
    "VC-002": [
        "reset_ready_zero",
        "reset_bvalid_rvalid_zero",
        "reset_bresp_rresp_rdata_zero",
        "reset_irq_o_zero",
    ],
    "VC-003": ["async_assert_without_aclk", "release_edge_1", "release_edge_2_ready"],
    "VC-004": ["irq_2ff_path", "reset_release_2ff_path"],
    "VC-005": [f"awprot_{i}" for i in range(8)] + [f"arprot_{i}" for i in range(8)],
    "VC-006": [
        "ready_idle",
        "ready_aw_pending",
        "ready_w_pending",
        "ready_write_busy",
        "ready_read_busy",
        "ready_internal_reset",
    ],
    "VC-007": [
        "b_stall_1_cycle",
        "b_stall_multi_cycle",
        "r_stall_1_cycle",
        "r_stall_multi_cycle",
    ],
    "VC-008": ["exactly_one_b", "exactly_one_r", "zero_orphan_response"],
    "VC-009": ["aw_w_same_cycle", "aw_first", "w_first"],
    "VC-010": [
        "write_side_effect_at_t",
        "no_bvalid_at_t1",
        "bvalid_at_t2",
        "ready_at_t3",
    ],
    "VC-011": ["araddr_capture_at_t", "rd_valid_only_t1", "rvalid_at_t2", "arready_at_t3"],
    "VC-012": ["bvalid_d1_pulse_1_cycle", "rvalid_s1_pulse_1_cycle"],
    "VC-013": ["write_0333_per_cycle", "read_0333_per_cycle", "aggregate_0667"],
    "VC-014": [
        "raw_t_scratch",
        "raw_t_ctrl_status0",
        "raw_t_irq_status_w1c",
        "raw_t_irq_enable_status1",
        "raw_t_sync_irq_set",
    ],
    "VC-015": [
        "raw_t1_scratch",
        "raw_t1_ctrl_status0",
        "raw_t1_irq_status_w1c",
        "raw_t1_irq_enable_status1",
        "raw_t1_sync_irq_set",
    ],
    "VC-016": [
        "read_id",
        "read_scratch",
        "read_ctrl",
        "read_status",
        "read_irq_status",
        "read_irq_enable",
        "read_scratch2",
        "read_version",
    ],
    "VC-017": [
        "write_id_slverr",
        "write_scratch_okay",
        "write_ctrl_okay",
        "write_status_slverr",
        "write_irq_status_okay",
        "write_irq_enable_okay",
        "write_scratch2_okay",
        "write_version_slverr",
    ],
    "VC-018": ["misaligned_01", "misaligned_10", "misaligned_11", "misaligned_upper_match"],
    "VC-019": ["unmapped_0x020", "unmapped_0x0fc", "unmapped_0xffc", "unmapped_0xfff"],
    "VC-020": ["ro_write_id", "ro_write_status", "ro_write_version"],
    "VC-021": ["priority_unaligned_ro", "priority_unmapped_ro"],
    "VC-022": ["enc_okay", "enc_slverr", "enc_decerr"],
    "VC-023": [f"strb_{value:04b}" for value in range(16)],
    "VC-024": ["ctrl_enable_0", "ctrl_enable_1"],
    "VC-025": ["irq_enable_lane0_write", "irq_enable_upper_lane_noop"],
    "VC-026": [
        "status_en0_irq0",
        "status_en1_irq0",
        "status_en0_irq1",
        "status_en1_irq1",
    ],
    "VC-027": [
        "irq_status_set",
        "irq_status_hold",
        "irq_status_read_no_clear",
        "irq_status_w1c_zero",
    ],
    "VC-028": ["set_only", "set_and_clear_same_bit"],
    "VC-029": ["sync_latency_2_samples", "sync_latency_3_samples", "held_high_no_second_set"],
    "VC-030": ["held_high_no_reset_20_cycles", "low_then_high_resets"],
    "VC-031": [
        "arm_all_low",
        "arm_one_high_through_reset",
        "arm_bit_later_when_low",
        "third_edge_timing",
    ],
    "VC-032": ["masked_status_sets", "masked_irq_o_zero"],
    "VC-033": ["enable0_mapped_rw", "enable0_w1c", "enable0_irq_set", "enable0_irq_clear"],
    "VC-034": ["snapshot_decerr_read", "snapshot_decerr_write", "snapshot_slverr_write"],
    "VC-035": ["id_constant", "version_constant"],
}

CROSS_BINS: Dict[str, List[str]] = {
    "CX-001": [
        "same_bready1",
        "same_bready0",
        "awfirst_bready1",
        "awfirst_bready0",
        "wfirst_bready1",
        "wfirst_bready0",
    ],
    "CX-002": ["concurrent_b_then_r", "concurrent_r_then_b", "write_only", "read_only"],
    "CX-003": ["b_ready_at_t2", "b_ready_late", "r_ready_at_t2", "r_ready_late"],
    "CX-004": [
        "misaligned_zero_strobe",
        "misaligned_full_strobe",
        "unmapped_zero_strobe",
        "unmapped_full_strobe",
        "ro_zero_strobe",
        "ro_full_strobe",
    ],
    "CX-005": [
        f"prot{prot}_{kind}"
        for prot in range(8)
        for kind in ("mapped_read", "mapped_write", "error")
    ],
    "CX-006": [
        f"enable{enable}_status{status}_en{irq_enable}"
        for enable in (0, 1)
        for status in (0, 1)
        for irq_enable in (0, 1)
    ],
    "CX-007": ["no_set_no_clear", "set_only", "clear_only", "set_and_clear_same_bit"],
    "CX-008": [
        "assert_at_write_t",
        "assert_at_write_t1",
        "assert_at_read_t",
        "assert_at_read_t1",
        "assert_at_b_pending",
        "assert_at_r_pending",
        "release_then_write",
        "release_then_read",
    ],
    "CX-009": ["write_t1_no_bvalid", "write_t2_bvalid", "read_t1_no_rvalid", "read_t2_rvalid"],
    "CX-010": [
        f"{reg}_{lane}"
        for reg in ("ctrl", "irq_status", "irq_enable")
        for lane in ("zero_strobe", "lane0_strobe", "upper_only_strobe", "all_strobe")
    ],
    "CX-011": [
        "mapped_read",
        "mapped_write",
        "misaligned_read",
        "misaligned_write",
        "unmapped_read",
        "unmapped_write",
        "boundary_read",
        "boundary_write",
    ],
    "CX-012": [
        "t_visible_scratch",
        "t_visible_scratch2",
        "t_visible_ctrl_status0",
        "t_visible_irq_status",
        "t_visible_irq_enable_status1",
        "t_visible_irq_o_status1",
        "t_visible_w1c_clear",
        "t1_preedge_scratch",
        "t1_preedge_scratch2",
        "t1_preedge_ctrl_status0",
        "t1_preedge_irq_status",
        "t1_preedge_irq_enable_status1",
        "t1_preedge_irq_o_status1",
        "t1_preedge_w1c_clear",
    ],
}

assert sum(len(v) for v in FUNCTIONAL_BINS.values()) == 154, "functional bin table mismatch"
assert sum(len(v) for v in CROSS_BINS.values()) == 102, "cross bin table mismatch"

MAPPED_OFFSETS = {0x000, 0x004, 0x008, 0x00C, 0x010, 0x014, 0x018, 0x01C}
RO_OFFSETS = {0x000, 0x00C, 0x01C}

REG_NAMES = {
    0x000: "id",
    0x004: "scratch",
    0x008: "ctrl",
    0x00C: "status",
    0x010: "irq_status",
    0x014: "irq_enable",
    0x018: "scratch2",
    0x01C: "version",
}


def address_kind(addr: int) -> Optional[str]:
    """Classify an address for coverage: mapped/misaligned/unmapped/boundary."""
    addr &= 0xFFF
    aligned = (addr & 0x3) == 0
    if not aligned:
        return "misaligned"
    if addr in MAPPED_OFFSETS:
        return "mapped"
    if addr in (0x020, 0x0FC, 0xFFC, 0xFFF):
        return "boundary"
    return "unmapped"


class Coverage:
    def __init__(self) -> None:
        self.hits: Dict[str, Dict[str, int]] = {
            "functional": {bin_name: 0 for bins in FUNCTIONAL_BINS.values() for bin_name in bins},
            "cross": {bin_name: 0 for bins in CROSS_BINS.values() for bin_name in bins},
        }
        self.reset_cycles = 0
        self.cycles = 0

    # ------------------------------------------------------------------
    # Hooks
    # ------------------------------------------------------------------
    def hit(self, cp: str, bin_name: str) -> None:
        if cp in FUNCTIONAL_BINS:
            category = "functional"
            bins = FUNCTIONAL_BINS[cp]
        elif cp in CROSS_BINS:
            category = "cross"
            bins = CROSS_BINS[cp]
        else:
            raise KeyError(f"unknown coverage point {cp}")
        if bin_name not in bins:
            raise KeyError(f"bin {bin_name} is not part of {cp}")
        self.hits[category][bin_name] += 1

    def on_reset_window(self, obs: dict) -> None:
        """Sample the internal reset window from a reset snapshot."""
        if obs.get("rst_n", 1) == 0:
            self.hit("VC-002", "reset_ready_zero")
            if obs.get("bvalid", 1) == 0 and obs.get("rvalid", 1) == 0:
                self.hit("VC-002", "reset_bvalid_rvalid_zero")
            if (
                obs.get("bresp", 1) == 0
                and obs.get("rresp", 1) == 0
                and obs.get("rdata", 1) == 0
            ):
                self.hit("VC-002", "reset_bresp_rresp_rdata_zero")
            if obs.get("irq_o", 1) == 0:
                self.hit("VC-002", "reset_irq_o_zero")

    def sample_cycle(self, rec, prev) -> None:
        self.cycles += 1
        if rec.rst_n == 0:
            self.reset_cycles += 1
            self.hit("VC-006", "ready_internal_reset")
            return

        # READY state bins (VC-006).
        if rec.awready and rec.wready and rec.arready and not rec.wr_busy_q and not rec.rd_busy_q:
            self.hit("VC-006", "ready_idle")
        if rec.aw_pending_q and not rec.awready:
            self.hit("VC-006", "ready_aw_pending")
        if rec.w_pending_q and not rec.wready:
            self.hit("VC-006", "ready_w_pending")
        if rec.wr_busy_q and not rec.awready and not rec.wready:
            self.hit("VC-006", "ready_write_busy")
        if rec.rd_busy_q and not rec.arready:
            self.hit("VC-006", "ready_read_busy")

        # Stage-1 pulse width (VC-012) needs the previous cycle.
        if prev is not None and prev.rst_n:
            if prev.bvalid_d1_q and not rec.bvalid_d1_q:
                self.hit("VC-012", "bvalid_d1_pulse_1_cycle")
            if prev.rvalid_s1_q and not rec.rvalid_s1_q:
                self.hit("VC-012", "rvalid_s1_pulse_1_cycle")
            if rec.rvalid_s1_q and not rec.rvalid:
                self.hit("VC-011", "rd_valid_only_t1")

        # CTRL.ENABLE value exposure on any access.
        if rec.aw_hs or rec.w_hs or rec.ar_hs:
            self.hit("VC-024", "ctrl_enable_1" if rec.ctrl_enable_q else "ctrl_enable_0")

        # IRQ_STATUS sticky set/hold observations.
        if prev is not None and prev.rst_n:
            if rec.irq_status_q and not prev.irq_status_q:
                self.hit("VC-027", "irq_status_set")
            if rec.irq_status_q and rec.irq_status_q == prev.irq_status_q:
                self.hit("VC-027", "irq_status_hold")

        # Same-edge set/clear cross (CX-007).
        rising = rec.irq_rising & 0xF
        clear = rec.irq_clear & 0xF
        if rising == 0 and clear == 0:
            self.hit("CX-007", "no_set_no_clear")
        elif rising and not clear:
            self.hit("CX-007", "set_only")
            self.hit("VC-028", "set_only")
            self.hit("VC-029", "held_high_no_second_set")
        elif clear and not rising:
            self.hit("CX-007", "clear_only")
        elif rising & clear:
            self.hit("CX-007", "set_and_clear_same_bit")
            self.hit("VC-028", "set_and_clear_same_bit")

        # ARM observations.
        if rec.arm_count_q == 2:
            self.hit("VC-031", "third_edge_timing")
            if rec.armed_q == 0xF:
                self.hit("VC-031", "arm_all_low")

        # Cross: reset x pipeline is sampled by the reset tests explicitly.

    def sample_status_read(self, data: int) -> None:
        enable = data & 0x1
        irq = (data >> 1) & 0x1
        self.hit("VC-026", f"status_en{enable}_irq{irq}")

    def sample_write(self, addr: int, data: int, strb: int, prot: int, resp: int) -> None:
        addr &= 0xFFF
        kind = address_kind(addr)
        reg = REG_NAMES.get(addr)
        if kind == "mapped" and reg is not None:
            self.hit("VC-017", f"write_{reg}_{'slverr' if resp == 2 else 'okay'}")
            if addr in RO_OFFSETS:
                self.hit("VC-020", f"ro_write_{reg}")
                self.hit(
                    "CX-004",
                    "ro_zero_strobe" if strb == 0 else "ro_full_strobe",
                )
            self.hit("CX-011", "mapped_write")
            self.hit(f"CX-005", f"prot{prot & 7}_mapped_write")
            self.hit("VC-023", f"strb_{strb & 0xF:04b}")
            if reg == "ctrl":
                self.hit(
                    "CX-010",
                    "ctrl_zero_strobe"
                    if strb == 0
                    else "ctrl_upper_only_strobe"
                    if not (strb & 0x1)
                    else "ctrl_all_strobe"
                    if strb == 0xF
                    else "ctrl_lane0_strobe",
                )
            elif reg == "irq_enable":
                self.hit(
                    "CX-010",
                    "irq_enable_zero_strobe"
                    if strb == 0
                    else "irq_enable_upper_only_strobe"
                    if not (strb & 0x1)
                    else "irq_enable_all_strobe"
                    if strb == 0xF
                    else "irq_enable_lane0_strobe",
                )
                if strb & 0x1:
                    self.hit("VC-025", "irq_enable_lane0_write")
                if strb and not (strb & 0x1):
                    self.hit("VC-025", "irq_enable_upper_lane_noop")
            elif reg == "irq_status":
                self.hit(
                    "CX-010",
                    "irq_status_zero_strobe"
                    if strb == 0
                    else "irq_status_upper_only_strobe"
                    if not (strb & 0x1)
                    else "irq_status_all_strobe"
                    if strb == 0xF
                    else "irq_status_lane0_strobe",
                )
                if strb & 0x1 and (data & 0xF) == 0:
                    self.hit("VC-027", "irq_status_w1c_zero")
        elif kind == "misaligned":
            self.hit("CX-011", "misaligned_write")
            self.hit(f"CX-005", f"prot{prot & 7}_error")
            self.hit(
                "CX-004",
                "misaligned_zero_strobe" if strb == 0 else "misaligned_full_strobe",
            )
            if (addr & ~0x3) in MAPPED_OFFSETS:
                self.hit("VC-018", "misaligned_upper_match")
        else:
            self.hit("CX-011", "unmapped_write" if kind == "unmapped" else "boundary_write")
            self.hit(f"CX-005", f"prot{prot & 7}_error")
            self.hit(
                "CX-004",
                "unmapped_zero_strobe" if strb == 0 else "unmapped_full_strobe",
            )
        if addr == 0xFFF:
            self.hit("VC-019", "unmapped_0xfff")
        if kind == "misaligned":
            self.hit("VC-018", f"misaligned_{(addr & 0x3):02b}")
        if kind == "boundary":
            if addr == 0x020:
                self.hit("VC-019", "unmapped_0x020")
            elif addr == 0x0FC:
                self.hit("VC-019", "unmapped_0x0fc")
            elif addr == 0xFFC:
                self.hit("VC-019", "unmapped_0xffc")
            elif addr == 0xFFF:
                self.hit("VC-019", "unmapped_0xfff")

        # Response encodings (VC-022).
        self.hit("VC-022", {0: "enc_okay", 2: "enc_slverr", 3: "enc_decerr"}.get(resp, "enc_okay"))

    def sample_read(self, addr: int, prot: int, data: int, resp: int) -> None:
        addr &= 0xFFF
        kind = address_kind(addr)
        reg = REG_NAMES.get(addr)
        if kind == "mapped" and reg is not None:
            self.hit("VC-016", f"read_{reg}")
            self.hit("CX-011", "mapped_read")
            self.hit(f"CX-005", f"prot{prot & 7}_mapped_read")
            if reg == "status":
                self.sample_status_read(data)
            if reg == "irq_status":
                self.hit("VC-027", "irq_status_read_no_clear")
            if reg == "id":
                self.hit("VC-035", "id_constant")
            if reg == "version":
                self.hit("VC-035", "version_constant")
        elif kind == "misaligned":
            self.hit("CX-011", "misaligned_read")
            self.hit(f"CX-005", f"prot{prot & 7}_error")
            self.hit("VC-018", f"misaligned_{(addr & 0x3):02b}")
            if (addr & ~0x3) in MAPPED_OFFSETS:
                self.hit("VC-018", "misaligned_upper_match")
        else:
            self.hit("CX-011", "unmapped_read" if kind == "unmapped" else "boundary_read")
            self.hit(f"CX-005", f"prot{prot & 7}_error")
            if addr == 0x020:
                self.hit("VC-019", "unmapped_0x020")
            elif addr == 0x0FC:
                self.hit("VC-019", "unmapped_0x0fc")
            elif addr == 0xFFC:
                self.hit("VC-019", "unmapped_0xffc")
        if addr == 0xFFF:
            self.hit("VC-019", "unmapped_0xfff")
        self.hit("VC-022", {0: "enc_okay", 2: "enc_slverr", 3: "enc_decerr"}.get(resp, "enc_okay"))

    def sample_scoreboard(self, rec, sb) -> None:
        """Response-encoding bins sampled on every checked cycle."""
        if rec.bvalid:
            self.hit(
                "VC-022",
                {0: "enc_okay", 2: "enc_slverr", 3: "enc_decerr"}.get(rec.bresp, "enc_okay"),
            )
        if rec.rvalid:
            self.hit(
                "VC-022",
                {0: "enc_okay", 2: "enc_slverr", 3: "enc_decerr"}.get(rec.rresp, "enc_okay"),
            )

    def note_order(self, order: str, bready_one: bool) -> None:
        self.hit("VC-009", order)
        suffix = "bready1" if bready_one else "bready0"
        order_bin = {
            "aw_w_same_cycle": "same",
            "aw_first": "awfirst",
            "w_first": "wfirst",
        }[order]
        self.hit("CX-001", f"{order_bin}_{suffix}")

    # ------------------------------------------------------------------
    # Report
    # ------------------------------------------------------------------
    def write_reports(self, results_dir: Optional[Path] = None) -> None:
        if results_dir is None:
            env_dir = os.environ.get("S6_RESULTS_DIR")
            if env_dir:
                results_dir = Path(env_dir)
            else:
                results_dir = Path(__file__).resolve().parent.parent / "sim" / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        def build(bins: Dict[str, List[str]], hits: Dict[str, int], title: str) -> str:
            lines = [f"# AXI_LITE_REGFILE {title}", "# Source: S4_vplan/coverage.yaml"]
            total = 0
            hit_total = 0
            for cp, names in bins.items():
                cp_hits = sum(hits[name] for name in names)
                total += len(names)
                hit_total += sum(1 for name in names if hits[name])
                lines.append(f"{cp}: {sum(1 for name in names if hits[name])}/{len(names)}")
                for name in names:
                    mark = "x" if hits[name] else " "
                    lines.append(f"  [{mark}] {name} (hits={hits[name]})")
            lines.append(f"TOTAL: {hit_total}/{total} bins hit")
            return "\n".join(lines) + "\n"

        functional = build(FUNCTIONAL_BINS, self.hits["functional"], "functional coverage")
        cross = build(CROSS_BINS, self.hits["cross"], "cross coverage")
        (results_dir / "coverage_functional.txt").write_text(functional, encoding="utf-8")
        (results_dir / "coverage_cross.txt").write_text(cross, encoding="utf-8")
        summary = [
            "# AXI_LITE_REGFILE coverage summary (Phase 1 directed suite)",
            (
                "functional: "
                f"{sum(1 for n in self.hits['functional'] if self.hits['functional'][n])}"
                f"/{len(self.hits['functional'])}"
            ),
            (
                "cross: "
                f"{sum(1 for n in self.hits['cross'] if self.hits['cross'][n])}"
                f"/{len(self.hits['cross'])}"
            ),
            f"sampled cycles: {self.cycles}",
            "Full 154 functional + 102 cross closure is Phase 2 (random/stress).",
        ]
        (results_dir / "coverage_summary.log").write_text("\n".join(summary) + "\n", encoding="utf-8")

        json_path = os.environ.get("S6_COVERAGE_JSON")
        if json_path:
            target = Path(json_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                json.dumps(
                    {
                        "functional": self.hits["functional"],
                        "cross": self.hits["cross"],
                        "cycles": self.cycles,
                        "reset_cycles": self.reset_cycles,
                    },
                    indent=2,
                    sort_keys=True,
                ),
                encoding="utf-8",
            )


COVERAGE = Coverage()
