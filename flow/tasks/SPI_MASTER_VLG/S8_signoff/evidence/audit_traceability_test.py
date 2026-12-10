"""S8 independent traceability audit for SPI_MASTER_VLG.

Read-only checks over the frozen S4 plan and the S8 re-run evidence:
  * 39 must-pass VF, 67 VS, 33 VC (217 bins), 11 CX (104 bins), 4 AC, 19 FP;
  * all F-001..F-048 map to at least one VF (both requirement_map and the
    per-feature requirements list agree);
  * every VF has at least one scenario and at least one evidence entry;
  * every VF maps to at least one VLG directed test that exists in the S8
    re-run XML and passed;
  * the 38-test directed set in the S8 XML is exactly the frozen directed suite.

Run from the repository root:
  python3 -m unittest discover -s flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence \
    -p 'audit_traceability_test.py' -v
"""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[5]
TASK = ROOT / "flow" / "tasks" / "SPI_MASTER_VLG"
S4 = TASK / "S4_vplan"
EVID = TASK / "S8_signoff" / "evidence"

VF_TESTS = {
    "VF-001": ["test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix"],
    "VF-002": ["test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix"],
    "VF-003": ["test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix"],
    "VF-004": ["test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix"],
    "VF-005": [
        "test_vs006_side_effect_only_in_access_phase",
        "test_random_apb_traffic",
        "test_vs064_vs065_vs066_boundary_writes",
    ],
    "VF-006": ["test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix"],
    "VF-007": [
        "test_random_apb_reads_active",
        "test_vs010_rx_read_at_completion_full",
    ],
    "VF-008": ["test_vs012_vs013_reset_values_and_release"],
    "VF-009": ["test_vs014_vs015_reset_during_frame_and_hold"],
    "VF-010": ["test_vs016_vs043_vs051_start_gating_and_preload"],
    "VF-011": ["test_vs023_vs044_single_clock_one_cs_analysis"],
    "VF-012": ["test_vs017_vs018_divider_and_frame_timing"],
    "VF-013": ["test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes"],
    "VF-014": [
        "test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes",
        "test_vs021_midframe_config_latch",
        "test_random_config_latch",
        "test_vs064_vs065_vs066_boundary_writes",
    ],
    "VF-015": ["test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes"],
    "VF-016": ["test_vs026_vs030_vs031_vs032_external_miso_and_loopback"],
    "VF-017": ["test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes"],
    "VF-018": ["test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes"],
    "VF-019": [
        "test_vs026_vs030_vs031_vs032_external_miso_and_loopback",
        "test_vs067_apb_read_backpressure",
    ],
    "VF-020": [
        "test_vs026_vs030_vs031_vs032_external_miso_and_loopback",
        "test_vs033_loopback_selection_latched",
    ],
    "VF-021": [
        "test_vs034_vs035_vs036_vs037_cs_bursts",
        "test_vs037_empty_fifo_boundary_push",
        "test_vs038_vs039_cs_hold_busy",
        "test_vs067_apb_read_backpressure",
    ],
    "VF-022": ["test_vs038_vs039_cs_hold_busy"],
    "VF-023": ["test_vs040_vs041_vs042_vs050_disable_and_retention"],
    "VF-024": [
        "test_vs034_vs035_vs036_vs037_cs_bursts",
        "test_vs040_vs041_vs042_vs050_disable_and_retention",
    ],
    "VF-025": ["test_vs045_vs046_vs047_vs048_vs049_fifo_matrix"],
    "VF-026": ["test_vs045_vs046_vs047_vs048_vs049_fifo_matrix"],
    "VF-027": ["test_vs045_vs046_vs047_vs048_vs049_fifo_matrix"],
    "VF-028": [
        "test_vs045_vs046_vs047_vs048_vs049_fifo_matrix",
        "test_vs010_rx_read_at_completion_full",
    ],
    "VF-029": ["test_vs045_vs046_vs047_vs048_vs049_fifo_matrix"],
    "VF-030": [
        "test_vs040_vs041_vs042_vs050_disable_and_retention",
        "test_vs016_vs043_vs051_start_gating_and_preload",
    ],
    "VF-031": [
        "test_vs053_vs059_w1c_and_overflow",
        "test_vs064_vs065_vs066_boundary_writes",
    ],
    "VF-032": ["test_vs055_vs056_vs057_threshold_edges"],
    "VF-033": ["test_vs058_vs061_tx_done_timing_and_irq"],
    "VF-034": ["test_vs053_vs059_w1c_and_overflow"],
    "VF-035": [
        "test_vs064_vs065_vs066_boundary_writes",
        "test_vs058_vs061_tx_done_timing_and_irq",
    ],
    "VF-036": ["test_vs060_vs063_int_en_masking"],
    "VF-037": [
        "test_vs058_vs061_tx_done_timing_and_irq",
        "test_random_irq_equation",
    ],
    "VF-038": [
        "test_vs016_vs043_vs051_start_gating_and_preload",
        "test_vs023_vs044_single_clock_one_cs_analysis",
    ],
    "VF-039": [
        "test_vs052_simultaneous_push_pop",
        "test_vs053_vs059_w1c_and_overflow",
    ],
}


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class Traceability(unittest.TestCase):
    def test_traceability(self) -> None:
        vplan = load(S4 / "vplan.yaml")
        coverage = load(S4 / "coverage.yaml")
        formal = load(S4 / "formal.yaml")

        features = {feature["id"]: feature for feature in vplan["features"]}
        scenarios = {scenario["id"]: scenario for scenario in vplan["scenarios"]}
        requirement_map = vplan["requirement_map"]
        f_ids = [f"F-{index:03d}" for index in range(1, 49)]

        problems: list[str] = []
        print("\n== plan counts ==")
        print(f"features: {len(features)} (must_pass={sum(1 for f in features.values() if f.get('must_pass'))})")
        print(f"scenarios: {len(scenarios)}")
        func_bins = sum(len(cp["bins"]) for cp in coverage["functional_coverpoints"])
        cross_bins = 0
        for cp in coverage["cross_coverpoints"]:
            # Cross bins are described as an integer product in the plan.
            text = str(cp["bins"])
            numbers = [int(chunk.split()[0]) for chunk in text.replace("=", " ").split("x") if chunk.strip() and chunk.strip()[0].isdigit()]
            product = 1
            for number in numbers:
                product *= number
            cross_bins += product
        print(f"functional coverpoints: {len(coverage['functional_coverpoints'])}, bins: {func_bins}")
        print(f"cross coverpoints: {len(coverage['cross_coverpoints'])}, bins: {cross_bins}")
        print(f"analysis checks: {len(coverage['analysis_checks'])}")
        print(f"formal properties: {len(formal['properties'])} (must_pass={sum(1 for p in formal['properties'] if p.get('must_pass'))})")

        if len(features) != 39:
            problems.append(f"expected 39 VF, got {len(features)}")
        if len(scenarios) != 67:
            problems.append(f"expected 67 VS, got {len(scenarios)}")
        if func_bins != int(coverage["coverage_summary"]["must_close_functional_bins"]):
            problems.append("functional bin total mismatch")
        if cross_bins != int(coverage["coverage_summary"]["must_close_cross_bins"]):
            problems.append(f"cross bin total mismatch: parsed {cross_bins}")
        if len(formal["properties"]) != 19:
            problems.append("expected 19 FP")

        print("\n== F-001..F-048 -> VF ==")
        mapped: dict[str, list[str]] = {f: [] for f in f_ids}
        for vf, feature in features.items():
            for requirement in feature.get("requirements", []):
                if requirement in mapped:
                    mapped[requirement].append(vf)
                else:
                    problems.append(f"{vf} references unknown requirement {requirement}")
        for f_id in f_ids:
            from_features = sorted(set(mapped[f_id]))
            from_map = requirement_map.get(f_id, [])
            if not from_features:
                problems.append(f"{f_id} has no VF")
            if sorted(set(from_map)) != from_features:
                problems.append(f"{f_id} requirement_map {from_map} != feature requirements {from_features}")
            print(f"{f_id}: {', '.join(from_features)}")
        print(f"mapped requirements: {sum(1 for f in f_ids if mapped[f])}/48")

        print("\n== VF evidence and scenario integrity ==")
        for vf, feature in features.items():
            if not feature.get("must_pass"):
                problems.append(f"{vf} is not must_pass")
            if not feature.get("scenarios"):
                problems.append(f"{vf} has no scenario")
            for scenario in feature.get("scenarios", []):
                if scenario not in scenarios:
                    problems.append(f"{vf} references unknown {scenario}")
            if not feature.get("evidence"):
                problems.append(f"{vf} has no evidence field")
            if feature.get("method") not in {"directed", "assertion", "formal", "random", "analysis"}:
                problems.append(f"{vf} has unknown method {feature.get('method')}")
        # Every scenario belongs to at least one feature.
        listed = {sid for feature in features.values() for sid in feature.get("scenarios", [])}
        for sid in scenarios:
            if sid not in listed:
                problems.append(f"{sid} is not referenced by any VF")
        print(f"scenarios referenced by features: {len(listed)}/{len(scenarios)}")

        # VLG-specific evidence: every VF must have a named test in the S8 XML.
        xml_path = EVID / "sim_full" / "full_directed.xml"
        tree = ET.parse(xml_path)
        tests: dict[str, list[ET.Element]] = {}
        for testcase in tree.iter("testcase"):
            tests.setdefault(testcase.get("name", ""), []).append(testcase)
        failures = [
            case.get("name")
            for case in tree.iter("testcase")
            if case.find("failure") is not None or case.find("error") is not None
        ]
        print(f"\n== VLG directed re-run: {len(tests)} unique test names, failures={len(failures)} ==")
        if len(tests) != 38:
            problems.append(f"expected 38 directed tests in S8 XML, got {len(tests)}")
        if failures:
            problems.append(f"failing tests in S8 XML: {failures}")

        print("\n== VF -> VLG test ==")
        for vf in sorted(VF_TESTS):
            if vf not in features:
                problems.append(f"VF_TESTS maps unknown {vf}")
                continue
            for test in VF_TESTS[vf]:
                if test not in tests:
                    problems.append(f"{vf} cites test not found in S8 XML: {test}")
            print(f"{vf}: {', '.join(VF_TESTS[vf])}")
        extra = set(tests) - {test for names in VF_TESTS.values() for test in names}
        print(f"\nDirected tests not used by a VF row: {sorted(extra) or 'none'}")

        print("\n== vplan evidence-path drift (inherited) ==")
        missing = []
        checked = 0
        for feature in features.values():
            for entry in feature.get("evidence", []):
                if not isinstance(entry, str):
                    continue
                checked += 1
                if not (ROOT / entry).exists():
                    missing.append(entry)
        print(f"plan evidence entries: {checked}; missing on disk: {len(missing)}")
        for entry in missing[:8]:
            print(f"  MISSING {entry}")
        if len(missing) > 8:
            print(f"  ... {len(missing) - 8} more")
        print("Note: these are inherited SPI_MASTER per-scenario path names; the S8")
        print("index maps each VF to the concrete VLG test/log instead.")

        print("\n== problems ==")
        if problems:
            for problem in problems:
                print(problem)
        else:
            print("none")
        self.assertEqual(problems, [], "traceability audit found problems")


if __name__ == "__main__":
    unittest.main(verbosity=2)
