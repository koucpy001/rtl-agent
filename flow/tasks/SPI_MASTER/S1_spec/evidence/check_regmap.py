#!/usr/bin/env python3
"""Validate S1_spec/regmap.yaml for the SPI_MASTER block.

Checks:
  * register offsets are 4-byte aligned and unique;
  * registers do not overlap the reserved address region;
  * every 32-bit register has each bit covered exactly once by a field or a
    reserved range;
  * field ranges are valid and do not overlap;
  * field resets are within the field width;
  * the register reset value equals the OR of the field reset values;
  * access values are in the allowed set.

Exit status 0 on success, 1 on failure.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ALLOWED_ACCESS = {"RW", "RO", "WO", "W1C"}
REG_WIDTH = 32
DATA_WIDTH = 32
ADDR_ALIGN = 4


def parse_bits(text: str) -> tuple[int, int]:
    text = str(text).strip()
    if ":" in text:
        high_text, low_text = text.split(":", 1)
        high, low = int(high_text, 0), int(low_text, 0)
    else:
        high = low = int(text, 0)
    if high < low:
        raise ValueError(f"bit range {text!r} has high < low")
    if low < 0 or high >= REG_WIDTH:
        raise ValueError(f"bit range {text!r} outside 0..{REG_WIDTH - 1}")
    return high, low


def bit_set(high: int, low: int) -> set[int]:
    return set(range(low, high + 1))


def check() -> list[str]:
    root = Path(__file__).resolve().parents[1]
    path = root / "regmap.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    errors: list[str] = []

    registers = data.get("registers")
    if not isinstance(registers, list) or not registers:
        return ["regmap.yaml: missing or empty registers list"]

    if data.get("data_width") != DATA_WIDTH:
        errors.append(f"data_width is {data.get('data_width')}, expected {DATA_WIDTH}")
    if data.get("address_alignment") != ADDR_ALIGN:
        errors.append(
            f"address_alignment is {data.get('address_alignment')}, expected {ADDR_ALIGN}"
        )

    seen_offsets: dict[int, str] = {}
    covered_regions: list[tuple[int, int, str]] = []

    for reg in registers:
        name = reg.get("name", "<unnamed>")
        offset = int(str(reg.get("offset", "0x0")), 0)
        if offset % ADDR_ALIGN:
            errors.append(f"{name}: offset 0x{offset:03x} is not {ADDR_ALIGN}-byte aligned")
        if offset in seen_offsets:
            errors.append(
                f"{name}: offset 0x{offset:03x} already used by {seen_offsets[offset]}"
            )
        seen_offsets[offset] = name

        reg_access = reg.get("access")
        if reg_access not in ALLOWED_ACCESS:
            errors.append(f"{name}: invalid register access {reg_access!r}")

        try:
            reg_reset = int(str(reg.get("reset", "0")), 0)
        except ValueError:
            errors.append(f"{name}: invalid register reset {reg.get('reset')!r}")
            reg_reset = 0

        used: set[int] = set()
        expected_reset = 0
        fields = reg.get("fields", [])
        if not isinstance(fields, list):
            errors.append(f"{name}: fields must be a list")
            fields = []

        for field in fields:
            fname = field.get("name", "<unnamed>")
            try:
                high, low = parse_bits(field.get("bits", "0"))
            except ValueError as exc:
                errors.append(f"{name}.{fname}: {exc}")
                continue
            bits = bit_set(high, low)
            overlap = used & bits
            if overlap:
                errors.append(
                    f"{name}.{fname}: bit overlap at {sorted(overlap)}"
                )
            used |= bits

            access = field.get("access")
            if access not in ALLOWED_ACCESS:
                errors.append(f"{name}.{fname}: invalid field access {access!r}")

            try:
                reset = int(str(field.get("reset", "0")), 0)
            except ValueError:
                errors.append(f"{name}.{fname}: invalid reset {field.get('reset')!r}")
                reset = 0
            width = high - low + 1
            if reset < 0 or reset >= (1 << width):
                errors.append(
                    f"{name}.{fname}: reset 0x{reset:x} does not fit in {width} bits"
                )
            expected_reset |= (reset & ((1 << width) - 1)) << low

        reserved = reg.get("reserved")
        if reserved:
            for item in str(reserved).split(","):
                item = item.strip()
                if not item:
                    continue
                try:
                    high, low = parse_bits(item)
                except ValueError as exc:
                    errors.append(f"{name}: reserved {exc}")
                    continue
                bits = bit_set(high, low)
                overlap = used & bits
                if overlap:
                    errors.append(
                        f"{name}: reserved range {item} overlaps fields at "
                        f"{sorted(overlap)}"
                    )
                used |= bits
        else:
            errors.append(f"{name}: reserved range is not explicit")

        missing = set(range(REG_WIDTH)) - used
        if missing:
            errors.append(
                f"{name}: bits {sorted(missing)} are neither fields nor reserved"
            )

        if expected_reset != reg_reset:
            errors.append(
                f"{name}: register reset 0x{reg_reset:08x} != field reset OR "
                f"0x{expected_reset:08x}"
            )

        covered_regions.append((offset, offset + ADDR_ALIGN - 1, name))

    # Reserved address regions must not overlap implemented registers.
    reserved_regions = data.get("reserved_regions", [])
    if not isinstance(reserved_regions, list):
        errors.append("reserved_regions must be a list")
        reserved_regions = []
    for region in reserved_regions:
        text = str(region.get("range", ""))
        if "-" not in text:
            errors.append(f"reserved region {text!r} is not a range")
            continue
        start_text, end_text = text.split("-", 1)
        start, end = int(start_text, 0), int(end_text, 0)
        if start > end:
            errors.append(f"reserved region {text!r} has start > end")
            continue
        for reg_start, reg_end, reg_name in covered_regions:
            if not (reg_end < start or reg_start > end):
                errors.append(
                    f"reserved region {text} overlaps register {reg_name}"
                )

    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return errors

    print(
        f"PASS: {len(registers)} registers, "
        f"{sum(len(reg.get('fields', [])) for reg in registers)} fields, "
        f"{len(reserved_regions)} reserved address region(s)"
    )
    print("PASS: offsets aligned and unique; all register bits covered exactly once")
    print("PASS: field resets fit; register resets equal the field reset OR")
    return []


if __name__ == "__main__":
    raise SystemExit(1 if check() else 0)
