#!/usr/bin/env python3
"""Transaction-level reference model for the SPI_MASTER block.

This model is the oracle for the S1 specification and is intended to be
imported by the cocotb testbench. It is deliberately independent of RTL signal
names: the TB talks to it through register transactions and FIFO operations.

Cycle accuracy
--------------
The model is **transaction-level and cycle-approximate**.

Modeled at byte granularity:
  * register read/write access rules and side effects;
  * TX/RX FIFO push, pop, full, empty, and overflow behavior;
  * frame start and completion, with a frame duration of
    16 * (DIV + 1) PCLK cycles;
  * mode, divider, and loopback latching at frame start;
  * threshold event detection, sticky flags, W1C clearing, masks, and IRQ;
  * enable, orderly stop, reset, and RX/TX overflow corner cases;
  * loopback and externally supplied MISO bytes.

Not modeled:
  * pin-level SCLK edge placement, duty-cycle jitter, or waveform shape;
  * CS setup and hold in individual PCLK cycles;
  * APB wait states (all accesses are one completed transaction);
  * same-cycle set/clear arbitration (API calls are applied in order; the RTL
    gives a set event priority over a W1C write);
  * X propagation, metastability, and asynchronous reset timing;
  * an external SPI slave (the TB supplies MISO bytes explicitly).

Public API
----------
    reset()
    apb_write(addr, data) / apb_read(addr)
    write_reg(name, value) / read_reg(name)
    push_tx(byte) / pop_rx()
    set_miso_byte(byte)
    tick(cycles=1) / run_until_idle(max_cycles=...)
    status_word() / status_dict()
    irq                         (property)
    snapshot()
    frame_cycles(div)           (static method)

Run the self-test:
    python flow/tasks/SPI_MASTER/S1_spec/model.py
"""

from __future__ import annotations

from collections import deque
from typing import Deque, Dict, Optional

# ---------------------------------------------------------------------------
# Register offsets and field masks (must match regmap.yaml)
# ---------------------------------------------------------------------------

REG_CTRL = 0x000
REG_CLK_DIV = 0x004
REG_STATUS = 0x008
REG_INT_EN = 0x00C
REG_INT_STATUS = 0x010
REG_TX_DATA = 0x014
REG_RX_DATA = 0x018
REG_TX_THRESH = 0x01C
REG_RX_THRESH = 0x020

REG_OFFSETS: Dict[str, int] = {
    "CTRL": REG_CTRL,
    "CLK_DIV": REG_CLK_DIV,
    "STATUS": REG_STATUS,
    "INT_EN": REG_INT_EN,
    "INT_STATUS": REG_INT_STATUS,
    "TX_DATA": REG_TX_DATA,
    "RX_DATA": REG_RX_DATA,
    "TX_THRESH": REG_TX_THRESH,
    "RX_THRESH": REG_RX_THRESH,
}

CTRL_ENABLE = 1 << 0
CTRL_MODE_SHIFT = 1
CTRL_MODE_MASK = 0x3
CTRL_LOOPBACK = 1 << 3

STATUS_BUSY = 1 << 0
STATUS_TX_FULL = 1 << 1
STATUS_TX_EMPTY = 1 << 2
STATUS_RX_FULL = 1 << 3
STATUS_RX_EMPTY = 1 << 4
STATUS_TX_LEVEL_SHIFT = 5
STATUS_RX_LEVEL_SHIFT = 10
STATUS_LEVEL_MASK = 0x1F

INT_TX_THRESH = 1 << 0
INT_RX_THRESH = 1 << 1
INT_TX_DONE = 1 << 2
INT_TX_OVF = 1 << 3
INT_RX_OVF = 1 << 4
INT_ALL = 0x1F

TX_FIFO_DEPTH = 16
RX_FIFO_DEPTH = 16
CLK_DIV_MASK = 0xFFFF
THRESH_MASK = 0x1F

DATA_MASK = 0xFF
ADDR_MASK = 0xFFF


class SpiMasterModel:
    """Transaction-level model of the SPI_MASTER block."""

    def __init__(self) -> None:
        self.reset()

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------

    def reset(self) -> None:
        """Reset the model to the documented reset state."""
        self.cycle = 0

        # Configuration registers.
        self.enabled = False
        self.mode = 0
        self.loopback = False
        self.div = 0
        self.tx_thresh = 0
        self.rx_thresh = 1
        self.int_en = 0
        self.int_status = 0

        # FIFOs.
        self.tx_fifo: Deque[int] = deque()
        self.rx_fifo: Deque[int] = deque()

        # Frame engine. cs_n is tracked coarsely (1 = high, 0 = low). The
        # SCLK field is only the idle level; the model does not toggle it.
        self.busy = False
        self.cs_n = 1
        self.sclk_idle_level = 0
        self.frame_tx_byte = 0
        self.frame_remaining = 0
        self.frame_mode = 0
        self.frame_div = 0
        self.frame_loopback = False
        self.frame_count = 0
        self.last_rx_byte: Optional[int] = None

        # TB-supplied MISO bytes for non-loopback frames.
        self.miso_queue: Deque[int] = deque()

        # Event bookkeeping. The empty FIFO is the initial level.
        self.tx_ovf_count = 0
        self.rx_ovf_count = 0
        self._tx_low_prev = 0 <= self.tx_thresh
        self._rx_high_prev = 0 >= self.rx_thresh

    # ------------------------------------------------------------------
    # Configuration properties
    # ------------------------------------------------------------------

    @property
    def cpol(self) -> int:
        """Current CPOL value from MODE[1]."""
        return (self.mode >> 1) & 0x1

    @property
    def cpha(self) -> int:
        """Current CPHA value from MODE[0]."""
        return self.mode & 0x1

    @property
    def irq(self) -> int:
        """Active-high level interrupt: |(INT_STATUS & INT_EN)."""
        return 1 if (self.int_status & self.int_en & INT_ALL) else 0

    # ------------------------------------------------------------------
    # FIFO API
    # ------------------------------------------------------------------

    @property
    def tx_level(self) -> int:
        return len(self.tx_fifo)

    @property
    def rx_level(self) -> int:
        return len(self.rx_fifo)

    def push_tx(self, value: int) -> bool:
        """Push one byte into the TX FIFO. Return True if accepted."""
        value &= DATA_MASK
        if len(self.tx_fifo) >= TX_FIFO_DEPTH:
            self._set_flag(INT_TX_OVF)
            self.tx_ovf_count += 1
            return False
        self.tx_fifo.append(value)
        self._tx_level_changed()
        return True

    def pop_rx(self) -> int:
        """Pop one byte from the RX FIFO. Return 0 when empty."""
        if not self.rx_fifo:
            return 0
        value = self.rx_fifo.popleft()
        self._rx_level_changed()
        return value

    def set_miso_byte(self, value: int) -> None:
        """Queue the MISO byte the external slave returns for the next frame."""
        self.miso_queue.append(value & DATA_MASK)

    # ------------------------------------------------------------------
    # Register API
    # ------------------------------------------------------------------

    def write_reg(self, name: str, value: int) -> None:
        key = name.upper()
        if key not in REG_OFFSETS:
            raise KeyError(f"unknown register: {name}")
        self.apb_write(REG_OFFSETS[key], value)

    def read_reg(self, name: str) -> int:
        key = name.upper()
        if key not in REG_OFFSETS:
            raise KeyError(f"unknown register: {name}")
        return self.apb_read(REG_OFFSETS[key])

    def apb_write(self, addr: int, data: int) -> None:
        """Apply one completed APB3 write access (zero wait states)."""
        addr &= ADDR_MASK
        if addr & 0x3:
            return  # Unaligned access is ignored.
        data &= 0xFFFFFFFF
        reg = addr & ~0x3

        if reg == REG_CTRL:
            self.enabled = bool(data & CTRL_ENABLE)
            self.mode = (data >> CTRL_MODE_SHIFT) & CTRL_MODE_MASK
            self.loopback = bool(data & CTRL_LOOPBACK)
            if not self.busy:
                self.sclk_idle_level = self.cpol

        elif reg == REG_CLK_DIV:
            self.div = data & CLK_DIV_MASK

        elif reg == REG_STATUS:
            return  # Read-only.

        elif reg == REG_INT_EN:
            self.int_en = data & INT_ALL

        elif reg == REG_INT_STATUS:
            # W1C. The RTL gives a same-cycle set event priority; this
            # transaction-level model applies calls in order.
            self.int_status &= ~(data & INT_ALL)

        elif reg == REG_TX_DATA:
            self.push_tx(data & DATA_MASK)

        elif reg == REG_RX_DATA:
            return  # Read-only.

        elif reg == REG_TX_THRESH:
            self.tx_thresh = data & THRESH_MASK
            # A threshold write updates the event history but does not itself
            # set the flag.
            self._tx_low_prev = self.tx_level <= self.tx_thresh

        elif reg == REG_RX_THRESH:
            self.rx_thresh = data & THRESH_MASK
            self._rx_high_prev = self.rx_level >= self.rx_thresh

        # Unmapped and reserved addresses are ignored.

    def apb_read(self, addr: int) -> int:
        """Apply one completed APB3 read access (zero wait states)."""
        addr &= ADDR_MASK
        if addr & 0x3:
            return 0  # Unaligned access is ignored.
        reg = addr & ~0x3

        if reg == REG_CTRL:
            value = 0
            if self.enabled:
                value |= CTRL_ENABLE
            value |= (self.mode & CTRL_MODE_MASK) << CTRL_MODE_SHIFT
            if self.loopback:
                value |= CTRL_LOOPBACK
            return value

        if reg == REG_CLK_DIV:
            return self.div & CLK_DIV_MASK

        if reg == REG_STATUS:
            return self.status_word()

        if reg == REG_INT_EN:
            return self.int_en

        if reg == REG_INT_STATUS:
            return self.int_status

        if reg == REG_TX_DATA:
            return 0  # Write-only.

        if reg == REG_RX_DATA:
            return self.pop_rx()

        if reg == REG_TX_THRESH:
            return self.tx_thresh

        if reg == REG_RX_THRESH:
            return self.rx_thresh

        return 0  # Unmapped and reserved addresses.

    def status_word(self) -> int:
        """Return the STATUS register value."""
        value = 0
        if self.busy:
            value |= STATUS_BUSY
        if self.tx_level >= TX_FIFO_DEPTH:
            value |= STATUS_TX_FULL
        if self.tx_level == 0:
            value |= STATUS_TX_EMPTY
        if self.rx_level >= RX_FIFO_DEPTH:
            value |= STATUS_RX_FULL
        if self.rx_level == 0:
            value |= STATUS_RX_EMPTY
        value |= (self.tx_level & STATUS_LEVEL_MASK) << STATUS_TX_LEVEL_SHIFT
        value |= (self.rx_level & STATUS_LEVEL_MASK) << STATUS_RX_LEVEL_SHIFT
        return value

    def status_dict(self) -> Dict[str, object]:
        return {
            "busy": self.busy,
            "tx_full": self.tx_level >= TX_FIFO_DEPTH,
            "tx_empty": self.tx_level == 0,
            "rx_full": self.rx_level >= RX_FIFO_DEPTH,
            "rx_empty": self.rx_level == 0,
            "tx_level": self.tx_level,
            "rx_level": self.rx_level,
            "tx_thresh": self.tx_thresh,
            "rx_thresh": self.rx_thresh,
        }

    # ------------------------------------------------------------------
    # Time and frame engine
    # ------------------------------------------------------------------

    @staticmethod
    def frame_cycles(div: int) -> int:
        """PCLK cycles occupied by one frame: 16 * (DIV + 1)."""
        return 16 * ((div & CLK_DIV_MASK) + 1)

    def tick(self, cycles: int = 1) -> None:
        """Advance the model by one or more PCLK cycles."""
        if cycles < 0:
            raise ValueError("cycles must be non-negative")
        for _ in range(cycles):
            self._tick_once()
            self.cycle += 1

    def run_until_idle(self, max_cycles: Optional[int] = None) -> int:
        """Tick until no frame is active and no queued frame can start.

        When max_cycles is None, a generous bound is derived from the current
        divider and FIFO occupancy so that even DIV=65535 completes.
        """
        if max_cycles is None:
            max_cycles = 100 + (self.tx_level + 1) * self.frame_cycles(self.div)
        for _ in range(max_cycles):
            if not self.busy and (not self.enabled or not self.tx_fifo):
                return self.cycle
            self.tick()
        raise TimeoutError(
            f"model did not reach idle within {max_cycles} PCLK cycles"
        )

    def _tick_once(self) -> None:
        if self.busy:
            self.frame_remaining -= 1
            if self.frame_remaining <= 0:
                self._complete_frame()
            return

        if self.enabled and self.tx_fifo:
            self._start_frame()

    def _start_frame(self) -> None:
        self.frame_tx_byte = self.tx_fifo.popleft()
        self.frame_mode = self.mode
        self.frame_div = self.div
        self.frame_loopback = self.loopback
        self.busy = True
        self.cs_n = 0
        self.sclk_idle_level = self.cpol
        self.frame_remaining = self.frame_cycles(self.frame_div)
        # A TX pop can cross the TX threshold.
        self._tx_level_changed()

    def _complete_frame(self) -> None:
        if self.frame_loopback:
            rx_byte = self.frame_tx_byte
        elif self.miso_queue:
            rx_byte = self.miso_queue.popleft()
        else:
            rx_byte = 0

        self.last_rx_byte = rx_byte

        if self.rx_level < RX_FIFO_DEPTH:
            self.rx_fifo.append(rx_byte)
            self._rx_level_changed()
        else:
            self._set_flag(INT_RX_OVF)
            self.rx_ovf_count += 1

        self._set_flag(INT_TX_DONE)
        self.frame_count += 1
        self.busy = False

        if self.enabled and self.tx_fifo:
            # Back-to-back frame: CS stays low.
            self._start_frame()
        else:
            self.cs_n = 1
            self.sclk_idle_level = self.cpol

    # ------------------------------------------------------------------
    # Interrupt event helpers
    # ------------------------------------------------------------------

    def _set_flag(self, flag: int) -> None:
        self.int_status |= flag

    def _tx_level_changed(self) -> None:
        low = self.tx_level <= self.tx_thresh
        if low and not self._tx_low_prev:
            self._set_flag(INT_TX_THRESH)
        self._tx_low_prev = low

    def _rx_level_changed(self) -> None:
        high = self.rx_level >= self.rx_thresh
        if high and not self._rx_high_prev:
            self._set_flag(INT_RX_THRESH)
        self._rx_high_prev = high

    # ------------------------------------------------------------------
    # Observability
    # ------------------------------------------------------------------

    def snapshot(self) -> Dict[str, object]:
        """Return a scoreboard-friendly snapshot of the model state."""
        return {
            "cycle": self.cycle,
            "enabled": self.enabled,
            "busy": self.busy,
            "cs_n": self.cs_n,
            "sclk_idle_level": self.sclk_idle_level,
            "mode": self.mode,
            "cpol": self.cpol,
            "cpha": self.cpha,
            "div": self.div,
            "loopback": self.loopback,
            "tx_level": self.tx_level,
            "rx_level": self.rx_level,
            "tx_thresh": self.tx_thresh,
            "rx_thresh": self.rx_thresh,
            "int_en": self.int_en,
            "int_status": self.int_status,
            "irq": self.irq,
            "frame_count": self.frame_count,
            "tx_ovf_count": self.tx_ovf_count,
            "rx_ovf_count": self.rx_ovf_count,
            "last_rx_byte": self.last_rx_byte,
        }

    def __repr__(self) -> str:
        return (
            "SpiMasterModel("
            f"cycle={self.cycle}, enabled={self.enabled}, busy={self.busy}, "
            f"tx={self.tx_level}, rx={self.rx_level}, "
            f"int_status=0x{self.int_status:02x}, irq={self.irq})"
        )


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

def _check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def selftest() -> int:
    """Deterministic self-test covering normal operation and corner cases."""

    # 1. Reset values.
    m = SpiMasterModel()
    _check(m.apb_read(REG_CTRL) == 0, "reset CTRL")
    _check(m.apb_read(REG_CLK_DIV) == 0, "reset CLK_DIV")
    _check(m.apb_read(REG_STATUS) == 0x14, "reset STATUS")
    _check(m.apb_read(REG_INT_EN) == 0, "reset INT_EN")
    _check(m.apb_read(REG_INT_STATUS) == 0, "reset INT_STATUS")
    _check(m.apb_read(REG_TX_DATA) == 0, "reset TX_DATA read")
    _check(m.apb_read(REG_RX_DATA) == 0, "reset RX_DATA read")
    _check(m.apb_read(REG_TX_THRESH) == 0, "reset TX_THRESH")
    _check(m.apb_read(REG_RX_THRESH) == 1, "reset RX_THRESH")
    _check(m.irq == 0, "reset IRQ")
    _check(m.cs_n == 1, "reset CS high")
    _check(m.sclk_idle_level == 0, "reset SCLK idle low")

    # 2. Loopback burst, all interrupts enabled, W1C.
    m.write_reg("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
    m.write_reg("CLK_DIV", 0)
    m.write_reg("INT_EN", INT_ALL)
    payload = [0xA5, 0x3C, 0x00, 0xFF]
    for value in payload:
        _check(m.push_tx(value), "push_tx accepted")
    m.run_until_idle()
    _check(m.frame_count == len(payload), "frame_count after burst")
    received = [m.pop_rx() for _ in payload]
    _check(received == payload, "loopback data order")
    _check((m.int_status & INT_TX_DONE) != 0, "TX_DONE set")
    _check((m.int_status & INT_TX_THRESH) != 0, "TX_THRESH set at empty")
    _check((m.int_status & INT_RX_THRESH) != 0, "RX_THRESH set at first byte")
    _check(m.irq == 1, "IRQ asserted")
    m.write_reg("INT_STATUS", INT_ALL)
    _check(m.int_status == 0, "W1C clears all flags")
    _check(m.irq == 0, "IRQ clears with flags")

    # 3. All four modes in loopback.
    for mode in range(4):
        m.reset()
        m.write_reg("CTRL", CTRL_ENABLE | (mode << CTRL_MODE_SHIFT) | CTRL_LOOPBACK)
        m.write_reg("CLK_DIV", 1)
        _check(m.push_tx(0x81), "mode test push 1")
        _check(m.push_tx(0x7E), "mode test push 2")
        m.run_until_idle()
        _check(m.frame_count == 2, f"mode {mode} frame count")
        _check(m.pop_rx() == 0x81, f"mode {mode} byte 1")
        _check(m.pop_rx() == 0x7E, f"mode {mode} byte 2")

    # 4. TX overflow.
    m.reset()
    m.write_reg("CTRL", CTRL_ENABLE)
    for value in range(TX_FIFO_DEPTH):
        _check(m.push_tx(value), "TX fill")
    _check(m.tx_level == TX_FIFO_DEPTH, "TX full")
    _check(not m.push_tx(0xAA), "17th TX push rejected")
    _check(m.tx_level == TX_FIFO_DEPTH, "TX level stays full")
    _check((m.int_status & INT_TX_OVF) != 0, "TX_OVF set")

    # 5. RX overflow and RX empty read.
    m.reset()
    m.write_reg("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
    m.write_reg("INT_EN", INT_ALL)
    for value in range(TX_FIFO_DEPTH):
        _check(m.push_tx(value), "RX overflow fill")
    m.run_until_idle()
    _check(m.rx_level == RX_FIFO_DEPTH, "RX full after 16 frames")
    _check(m.push_tx(0x5A), "extra TX byte")
    m.run_until_idle()
    _check(m.rx_level == RX_FIFO_DEPTH, "RX stays full")
    _check((m.int_status & INT_RX_OVF) != 0, "RX_OVF set")
    _check((m.int_status & INT_TX_DONE) != 0, "TX_DONE set on overflow frame")
    expected = list(range(TX_FIFO_DEPTH))
    actual = [m.pop_rx() for _ in range(TX_FIFO_DEPTH)]
    _check(actual == expected, "RX FIFO retains oldest 16 bytes")
    _check(m.pop_rx() == 0, "RX empty read returns 0")
    _check((m.int_status & INT_RX_OVF) != 0, "RX empty read does not clear flags")

    # 6. Threshold events and clear-while-true.
    m.reset()
    m.write_reg("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
    m.write_reg("TX_THRESH", 1)
    m.write_reg("INT_EN", INT_TX_THRESH | INT_RX_THRESH)
    _check(m.push_tx(0x11), "threshold push 1")
    _check(m.push_tx(0x22), "threshold push 2")
    m.tick()  # Start first frame; a TX pop lowers the level to 1.
    _check((m.int_status & INT_TX_THRESH) != 0, "TX_THRESH event")
    m.write_reg("INT_STATUS", INT_TX_THRESH)
    _check((m.int_status & INT_TX_THRESH) == 0, "TX_THRESH W1C")
    m.run_until_idle()
    _check(
        (m.int_status & INT_TX_THRESH) == 0,
        "TX_THRESH does not reassert while condition remains true",
    )
    _check((m.int_status & INT_RX_THRESH) != 0, "RX_THRESH event")

    # Threshold write alone does not set the flag.
    m.reset()
    _check(m.push_tx(0x01), "threshold write push 1")
    _check(m.push_tx(0x02), "threshold write push 2")
    m.write_reg("TX_THRESH", 5)
    _check(
        (m.int_status & INT_TX_THRESH) == 0,
        "TX_THRESH write does not set flag",
    )

    # 7. Orderly disable: current frame completes, FIFOs retained.
    m.reset()
    m.write_reg("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
    m.write_reg("CLK_DIV", 3)
    _check(m.push_tx(0xAA), "disable push 1")
    _check(m.push_tx(0xBB), "disable push 2")
    m.tick()  # Start the first frame.
    _check(m.busy, "busy after frame start")
    m.write_reg("CTRL", CTRL_LOOPBACK)  # ENABLE = 0.
    m.run_until_idle()
    _check(not m.busy, "idle after orderly stop")
    _check(m.tx_level == 1, "second TX byte retained")
    _check(m.rx_level == 1, "first RX byte received")
    _check(m.pop_rx() == 0xAA, "first frame data")
    _check(m.cs_n == 1, "CS deasserted after stop")

    # 8. Reset during a frame.
    m.reset()
    m.write_reg("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
    m.write_reg("CLK_DIV", 2)
    _check(m.push_tx(0xCC), "reset test push")
    m.tick()
    _check(m.busy, "busy before reset")
    m.reset()
    _check(not m.busy, "idle after reset")
    _check(m.tx_level == 0, "TX cleared by reset")
    _check(m.rx_level == 0, "RX cleared by reset")
    _check(m.int_status == 0, "flags cleared by reset")
    _check(m.cs_n == 1, "CS high after reset")
    _check(m.sclk_idle_level == 0, "SCLK idle low after reset")

    # 9. Non-loopback MISO path.
    m.reset()
    m.write_reg("CTRL", CTRL_ENABLE)
    m.write_reg("CLK_DIV", 0)
    m.set_miso_byte(0x5A)
    _check(m.push_tx(0x3C), "MISO test push")
    m.run_until_idle()
    _check(m.pop_rx() == 0x5A, "MISO byte received")

    # 10. Preload while disabled, then enable.
    m.reset()
    _check(m.push_tx(0x77), "preload while disabled")
    m.write_reg("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
    m.run_until_idle()
    _check(m.pop_rx() == 0x77, "preloaded byte transmitted")

    # 11. Invalid, reserved, unaligned, RO-write, and WO-read accesses.
    m.reset()
    m.write_reg("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
    before = m.snapshot()
    _check(m.apb_read(0x024) == 0, "reserved read returns 0")
    m.apb_write(0x024, 0xFFFFFFFF)
    _check(m.apb_read(0x002) == 0, "unaligned read returns 0")
    m.apb_write(0x002, 0xFFFFFFFF)
    m.apb_write(REG_STATUS, 0xFFFFFFFF)
    _check(m.apb_read(REG_TX_DATA) == 0, "WO read returns 0")
    after = m.snapshot()
    _check(before["tx_level"] == after["tx_level"] == 0, "invalid access TX level")
    _check(before["rx_level"] == after["rx_level"] == 0, "invalid access RX level")
    _check(before["int_status"] == after["int_status"], "invalid access flags")
    _check(before["enabled"] == after["enabled"] == 1, "invalid access enable")

    # 12. IRQ mask and W1C.
    m.reset()
    m.write_reg("CTRL", CTRL_ENABLE)
    for value in range(TX_FIFO_DEPTH):
        _check(m.push_tx(value), "IRQ mask fill")
    _check(not m.push_tx(0xFF), "IRQ mask overflow")
    _check((m.int_status & INT_TX_OVF) != 0, "IRQ mask TX_OVF set")
    _check(m.irq == 0, "masked source does not assert IRQ")
    m.write_reg("INT_EN", INT_TX_OVF)
    _check(m.irq == 1, "enabled source asserts IRQ")
    m.write_reg("INT_EN", 0)
    _check(m.irq == 0, "disabled source deasserts IRQ")
    _check((m.int_status & INT_TX_OVF) != 0, "flag remains visible when masked")
    m.write_reg("INT_STATUS", INT_TX_OVF)
    _check((m.int_status & INT_TX_OVF) == 0, "TX_OVF W1C")

    # 13. Status levels and frame duration helper.
    m.reset()
    _check(m.status_word() == 0x14, "status reset word")
    _check(SpiMasterModel.frame_cycles(0) == 16, "frame cycles DIV=0")
    _check(SpiMasterModel.frame_cycles(1) == 32, "frame cycles DIV=1")
    _check(SpiMasterModel.frame_cycles(3) == 64, "frame cycles DIV=3")
    m.write_reg("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
    m.write_reg("CLK_DIV", 1)
    _check(m.push_tx(0x10), "status level push")
    _check(((m.status_word() >> STATUS_TX_LEVEL_SHIFT) & STATUS_LEVEL_MASK) == 1,
           "TX level field")
    _check((m.status_word() & STATUS_TX_EMPTY) == 0, "TX empty clear")
    m.tick()
    m.tick()
    _check(m.busy, "frame active after two ticks")
    _check((m.status_word() & STATUS_BUSY) != 0, "BUSY status set")
    m.run_until_idle()
    _check(m.rx_level == 1, "RX level after frame")
    _check(
        ((m.status_word() >> STATUS_RX_LEVEL_SHIFT) & STATUS_LEVEL_MASK) == 1,
        "RX level field",
    )
    _check((m.status_word() & STATUS_RX_EMPTY) == 0, "RX empty clear")

    # 14. Degenerate thresholds never produce a threshold event.
    m.reset()
    m.write_reg("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
    m.write_reg("RX_THRESH", 0)
    m.write_reg("TX_THRESH", 16)
    _check(m.push_tx(0x01), "degenerate threshold push")
    m.run_until_idle()
    _check((m.int_status & INT_RX_THRESH) == 0, "RX_THRESH=0 never sets")
    _check((m.int_status & INT_TX_THRESH) == 0, "TX_THRESH=16 never sets")

    print("SPI_MASTER S1 model self-test: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(selftest())
