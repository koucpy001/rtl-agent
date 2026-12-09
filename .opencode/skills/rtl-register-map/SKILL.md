---
name: RTL Register Map
description: Define a consistent register map with offsets, fields, access, reset, side effects, and reserved bits. Use for APB/AXI-Lite blocks or any software-visible interface.
---

# RTL Register Map

## When to use

The block has a software-visible register interface, or the spec references
control/status registers.

## Procedure

1. Choose the bus and width (for example APB3, 32-bit data). Record address
   alignment and endianness.
2. Allocate offsets on natural boundaries. Leave gaps explicit; never overlap
   fields or registers.
3. For each register, define:
   - name, offset, access (`RW`, `RO`, `WO`, `W1C`, `RC`, etc.);
   - reset value;
   - fields with bit ranges, access, reset, and description;
   - reserved bits and their read behavior;
   - read/write side effects.
4. Define interrupt semantics: source, mask, status, clear method, and
   behavior when a new event arrives during clear.
5. Define FIFO access semantics: push/pop side effects, full/empty behavior,
   thresholds, and error flags.
6. Check that every software-visible behavior in the spec has a register or
   status bit. Flag anything that cannot be observed.
7. Validate: no overlaps, no reserved bit used, reset values consistent with
   the spec, and all fields reachable.
8. Write `regmap.yaml` and reference it from `spec.md`.

## Checklist

- [ ] Offsets and widths align with the bus.
- [ ] Reserved bits are explicit and read as documented.
- [ ] Read/write side effects are stated.
- [ ] Interrupt clear is race-safe.
- [ ] FIFO thresholds match the architecture.
- [ ] Reset values are implementable.

## Common bugs

- A status bit that clears itself before software can read it.
- `W1C` implemented as `RW`, so software can set an interrupt.
- A reserved bit that accidentally changes behavior.
- A FIFO level register that is not synchronized to the read domain.
