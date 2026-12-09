"""Functional and cross coverage registration for SPI_MASTER.

The bin inventory is transcribed from ``S4_vplan/coverage.yaml``.  Phase 2a
registers every bin and records the basic hits produced by the directed suite;
Phase 2b is responsible for closing all 217 functional and 104 cross bins.

This module is intentionally independent of RTL and of the scoreboard.  Tests
call ``COVERAGE.hit(...)`` / ``COVERAGE.hit_cross(...)`` only for behavior they
have actually exercised.
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Set, Tuple

# ---------------------------------------------------------------------------
# Functional bins (VC-001..VC-033, 217 bins)
# ---------------------------------------------------------------------------

_MODE_BINS = [f"mode{mode}_cpol{(mode >> 1) & 1}_cpha{mode & 1}" for mode in range(4)]
_DIV_VALUES = [0, 1, 3, 15, 255, 65535]
_TX_LEVEL_BINS = [f"tx_level_{level}" for level in range(17)]
_RX_LEVEL_BINS = [f"rx_level_{level}" for level in range(17)]
_THRESH_VALUES = [0, 1, 15, 16, 17, 31]

FUNCTIONAL_BINS: Dict[str, List[str]] = {
    "VC-001": _MODE_BINS,
    "VC-002": [f"div_{div}" for div in _DIV_VALUES],
    "VC-003": [
        "loopback_off",
        "loopback_on",
        "off_to_on_midframe",
        "on_to_off_midframe",
    ],
    "VC-004": _TX_LEVEL_BINS,
    "VC-005": _RX_LEVEL_BINS,
    "VC-006": ["tx_full", "tx_empty", "rx_full", "rx_empty", "both_full", "both_empty"],
    "VC-007": ["burst_len_1", "burst_len_2", "burst_len_16", "cs_hold_after_final"],
    "VC-008": [
        "tx_empty_at_boundary",
        "tx_refill_before_boundary",
        "tx_push_at_empty_boundary",
        "cs_low_back_to_back",
        "cs_high_between_bursts",
    ],
    "VC-009": [
        "tx_ovf_set_on_17th_push",
        "tx_ovf_no_set_on_accepted_push",
        "tx_ovf_clear_w1c",
        "tx_ovf_irq_when_enabled",
    ],
    "VC-010": [
        "rx_ovf_set_on_17th_completion",
        "rx_ovf_discard_byte",
        "tx_done_set_same_frame",
        "rx_ovf_clear_w1c",
    ],
    "VC-011": [
        "tx_thresh_set",
        "rx_thresh_set",
        "tx_done_set",
        "tx_ovf_set",
        "rx_ovf_set",
    ],
    "VC-012": [
        "write1_clears",
        "write0_keeps",
        "read_keeps",
        "same_cycle_set_wins",
        "mixed_mask_clears_only_selected",
    ],
    "VC-013": [
        *[f"tx_thresh_{value}" for value in _THRESH_VALUES],
        *[f"rx_thresh_{value}" for value in _THRESH_VALUES],
        "clear_while_true_no_reassert",
        "rearm_after_false",
    ],
    "VC-014": [
        "unaligned_offset_1",
        "unaligned_offset_2",
        "unaligned_offset_3",
        "reserved_offset_0x024",
        "reserved_offset_0x100",
        "unmapped_offset_0xFFC",
        "ro_write_status",
        "ro_write_rx_data",
        "wo_read_tx_data",
        "reserved_high_bits",
    ],
    "VC-015": [
        "reset_idle",
        "reset_active_edge0",
        "reset_active_edge1",
        "reset_active_edge7",
        "reset_active_edge14",
        "reset_active_edge15",
        "reset_cs_hold",
        "post_reset_idle_until_enable",
    ],
    "VC-016": [
        "rst_sync_low_two_pclk",
        "rst_sync_release",
        "outputs_valid_after_release",
        "no_start_during_release",
    ],
    "VC-017": [
        "idle_mode_write",
        "active_edge0_write",
        "active_edge3_write",
        "active_edge8_write",
        "active_edge15_write",
        "div_write_at_boundary",
        "loopback_write_midframe",
    ],
    "VC-018": [
        "ctrl_at_idle_start",
        "ctrl_at_active_boundary",
        "clk_div_at_boundary",
        "tx_data_at_boundary",
        "rx_data_at_completion",
        "int_status_at_set_event",
        "tx_thresh_at_event",
        "rx_thresh_at_event",
    ],
    "VC-019": [
        "enable_1to0_midframe",
        "enable_0to1_before_boundary",
        "preload_while_disabled",
        "disable_idle_no_start",
        "fifo_retention_after_disable",
    ],
    "VC-020": [
        "tx_thresh_masked",
        "rx_thresh_masked",
        "tx_done_masked",
        "tx_ovf_masked",
        "rx_ovf_masked",
        "multiple_sources_enabled",
        "flag_visible_when_masked",
        "irq_sampled_after_edge",
    ],
    "VC-021": [
        "status_after_push",
        "status_after_pop",
        "status_during_active",
        "status_during_cs_hold",
        "status_after_reset",
        "status_random_checkpoint",
    ],
    "VC-022": [
        "read_ctrl_active",
        "read_clk_div_active",
        "read_status_active",
        "read_int_en_active",
        "read_int_status_active",
        "read_thresh_active",
        "read_rx_data_pop",
        "read_does_not_change_waveform",
    ],
    "VC-023": [
        "busy_high_in_cs_hold",
        "cs_low_exact_halfperiod",
        "sclk_latched_cpol",
        "no_sclk_edge_in_hold",
        "status_busy_in_hold",
    ],
    "VC-024": [
        "cpol0_idle",
        "cpol1_idle",
        "cpol0_cs_hold",
        "cpol1_cs_hold",
        "live_mode_change_in_idle",
    ],
    "VC-025": [
        "mode1_first_bit_at_edge0",
        "mode3_first_bit_at_edge0",
        "first_bit_sampled_at_edge1",
        "first_bit_held_between_edges",
    ],
    "VC-026": [
        "read_returns_precycle_head",
        "pop_then_discard",
        "rx_ovf_and_tx_done",
        "rx_level_15_after",
    ],
    "VC-027": [
        "write_alone_no_set",
        "write_while_condition_true_no_set",
        "write_at_event_genuine_transition",
        "history_rebase_no_spurious_set",
    ],
    "VC-028": ["tx_mem_all_zero", "rx_mem_all_zero", "pointers_zero", "level_zero"],
    "VC-029": [
        "enable0_no_start",
        "reset_no_start",
        "empty_fifo_no_start",
        "start_after_enable_and_push",
        "start_after_post_reset_enable",
    ],
    "VC-030": [
        "pready_high_setup",
        "pready_high_access",
        "prdata_valid_access",
        "pslverr_low",
        "two_cycle_transfer",
        "one_side_effect_per_access",
    ],
    "VC-031": [
        "bit_7_first",
        "bit_6_second",
        "bit_5_third",
        "bit_4_fourth",
        "bit_3_fifth",
        "bit_2_sixth",
        "bit_1_seventh",
        "bit_0_last",
        "no_lsb_first_order",
    ],
    "VC-032": [
        "tx_ovf_only",
        "rx_ovf_only",
        "both_ovf_set",
        "clear_tx_ovf_only",
        "clear_rx_ovf_only",
    ],
    "VC-033": [
        "sample_on_mode0_rising",
        "sample_on_mode1_falling",
        "sample_on_mode2_falling",
        "sample_on_mode3_rising",
        "no_sample_on_shift_edge",
        "rx_msb_first_assembly",
        "nonloopback_miso_mux",
    ],
}

# ---------------------------------------------------------------------------
# Cross bins (CX-001..CX-011, 104 bins)
# ---------------------------------------------------------------------------

CROSS_BINS: Dict[str, List[str]] = {
    "CX-001": [f"mode{mode}_div{div}" for mode in range(4) for div in _DIV_VALUES],
    "CX-002": [f"mode{mode}_loopback{int(loopback)}" for mode in range(4) for loopback in (0, 1)],
    "CX-003": [
        f"div{div}_{window}"
        for div in _DIV_VALUES
        for window in ("setup", "hold")
    ],
    "CX-004": [
        f"rx_full{int(full)}_{outcome}"
        for full in (0, 1)
        for outcome in ("push", "discard")
    ],
    "CX-005": [
        f"precycle_empty{int(empty)}_write{int(write)}"
        for empty in (0, 1)
        for write in (0, 1)
    ],
    "CX-006": [
        f"{flag}_{event}"
        for flag in ("tx_thresh", "rx_thresh", "tx_done", "tx_ovf", "rx_ovf")
        for event in ("event", "no_event")
    ],
    "CX-007": [
        f"read{int(read)}_rxstate_{state}"
        for read in (0, 1)
        for state in ("full", "not_full")
    ],
    "CX-008": [
        f"state_{state}_{phase}"
        for state in ("idle", "active", "cs_hold")
        for phase in ("assert", "release")
    ],
    "CX-009": [
        f"thresh{value}_{event}"
        for value in _THRESH_VALUES
        for event in ("pop", "push")
    ],
    "CX-010": [
        f"enable_{transition}_at_{position}"
        for transition in ("1to0", "0to1")
        for position in ("last_edge", "other")
    ],
    "CX-011": [
        f"reg_{reg}_at_{boundary}"
        for reg in (
            "ctrl",
            "clk_div",
            "tx_data",
            "rx_data",
            "int_status",
            "tx_thresh",
            "rx_thresh",
            "int_en",
        )
        for boundary in ("boundary", "non_boundary")
    ],
}

WAIVED_BINS: Dict[str, Set[str]] = {
    "CX-001": {"mode_change_during_burst_cpol_flip"},
}

WAIVER_IDS: Dict[str, str] = {
    "CX-001": "W-COV-001",
}


class CoverageModel:
    def __init__(self) -> None:
        self.functional_hits: Dict[str, Set[str]] = {
            vc: set() for vc in FUNCTIONAL_BINS
        }
        self.cross_hits: Dict[str, Set[str]] = {cx: set() for cx in CROSS_BINS}
        self.unknown_hits: List[Tuple[str, str]] = []

    # ------------------------------------------------------------------
    # Registration/checks
    # ------------------------------------------------------------------
    def registered_counts(self) -> Tuple[int, int]:
        return (
            sum(len(bins) for bins in FUNCTIONAL_BINS.values()),
            sum(len(bins) for bins in CROSS_BINS.values()),
        )

    def assert_registered(self) -> None:
        functional, cross = self.registered_counts()
        assert functional == 217, f"registered functional bins {functional} != 217"
        assert cross == 104, f"registered cross bins {cross} != 104"

    # ------------------------------------------------------------------
    # Hit API
    # ------------------------------------------------------------------
    def hit(self, vc_id: str, bin_name: str) -> None:
        if vc_id not in FUNCTIONAL_BINS:
            raise KeyError(f"unknown functional coverpoint {vc_id}")
        if bin_name not in FUNCTIONAL_BINS[vc_id]:
            self.unknown_hits.append((vc_id, bin_name))
            raise KeyError(f"unknown bin {vc_id}/{bin_name}")
        self.functional_hits[vc_id].add(bin_name)

    def hit_cross(self, cx_id: str, bin_name: str) -> None:
        if cx_id not in CROSS_BINS:
            raise KeyError(f"unknown cross coverpoint {cx_id}")
        if bin_name not in CROSS_BINS[cx_id]:
            self.unknown_hits.append((cx_id, bin_name))
            raise KeyError(f"unknown cross bin {cx_id}/{bin_name}")
        self.cross_hits[cx_id].add(bin_name)

    def hit_many(self, vc_id: str, bins: Iterable[str]) -> None:
        for bin_name in bins:
            self.hit(vc_id, bin_name)

    # ------------------------------------------------------------------
    # Convenience recorders
    # ------------------------------------------------------------------
    def record_mode(self, mode: int) -> None:
        self.hit("VC-001", _MODE_BINS[mode & 0x3])

    def record_div(self, div: int) -> None:
        bin_name = f"div_{div & 0xFFFF}"
        if bin_name in FUNCTIONAL_BINS["VC-002"]:
            self.hit("VC-002", bin_name)

    def record_mode_div(self, mode: int, div: int) -> None:
        self.record_mode(mode)
        self.record_div(div)
        cross_bin = f"mode{mode & 0x3}_div{div & 0xFFFF}"
        if cross_bin in CROSS_BINS["CX-001"]:
            self.hit_cross("CX-001", cross_bin)

    def record_loopback(self, enabled: bool) -> None:
        self.hit("VC-003", "loopback_on" if enabled else "loopback_off")

    def record_tx_level(self, level: int) -> None:
        if 0 <= level <= 16:
            self.hit("VC-004", f"tx_level_{level}")

    def record_rx_level(self, level: int) -> None:
        if 0 <= level <= 16:
            self.hit("VC-005", f"rx_level_{level}")

    def record_flag(self, flag: str) -> None:
        mapping = {
            "TX_THRESH": "tx_thresh_set",
            "RX_THRESH": "rx_thresh_set",
            "TX_DONE": "tx_done_set",
            "TX_OVF": "tx_ovf_set",
            "RX_OVF": "rx_ovf_set",
        }
        if flag not in mapping:
            raise KeyError(flag)
        self.hit("VC-011", mapping[flag])

    def record_burst(self, length: int) -> None:
        if length in (1, 2, 16):
            self.hit("VC-007", f"burst_len_{length}")

    def record_threshold(self, direction: str, value: int) -> None:
        prefix = "tx_thresh" if direction.lower() == "tx" else "rx_thresh"
        if value in _THRESH_VALUES:
            self.hit("VC-013", f"{prefix}_{value}")

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------
    def report(self) -> Dict[str, object]:
        functional_total, cross_total = self.registered_counts()
        functional_hit = sum(len(v) for v in self.functional_hits.values())
        cross_hit = sum(len(v) for v in self.cross_hits.values())
        functional_missing = {
            vc: sorted(set(FUNCTIONAL_BINS[vc]) - self.functional_hits[vc])
            for vc in FUNCTIONAL_BINS
            if FUNCTIONAL_BINS[vc] and set(FUNCTIONAL_BINS[vc]) != self.functional_hits[vc]
        }
        cross_missing = {
            cx: sorted(set(CROSS_BINS[cx]) - self.cross_hits[cx])
            for cx in CROSS_BINS
            if CROSS_BINS[cx] and set(CROSS_BINS[cx]) != self.cross_hits[cx]
        }
        return {
            "functional_total": functional_total,
            "functional_hit": functional_hit,
            "functional_missing": functional_missing,
            "cross_total": cross_total,
            "cross_hit": cross_hit,
            "cross_missing": cross_missing,
            "unknown_hits": list(self.unknown_hits),
            "waivers": {cx: WAIVER_IDS[cx] for cx in WAIVED_BINS},
        }

    def format_report(self) -> str:
        data = self.report()
        lines = [
            "COVERAGE SUMMARY",
            f"  functional: {data['functional_hit']}/{data['functional_total']} bins hit",
            f"  cross:      {data['cross_hit']}/{data['cross_total']} bins hit",
            f"  unknown:    {len(data['unknown_hits'])}",
        ]
        for vc, missing in sorted(data["functional_missing"].items()):
            lines.append(f"  MISSING {vc}: {', '.join(missing)}")
        for cx, missing in sorted(data["cross_missing"].items()):
            lines.append(f"  MISSING {cx}: {', '.join(missing)}")
        return "\n".join(lines)


# Process-wide coverage accumulator; cocotb tests share the Python process.
COVERAGE = CoverageModel()
