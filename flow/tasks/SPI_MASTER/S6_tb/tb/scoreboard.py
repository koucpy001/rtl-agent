"""Transaction-level scoreboard for the SPI_MASTER block.

The oracle is ``S1_spec/model.py``.  It is loaded by file path so the TB does
not depend on the repository being installed as a package and so a different
PYTHONPATH cannot silently pick up a different model revision.

The scoreboard is used at transaction boundaries (after an APB access or after
the RTL reaches CS-high idle).  Pin-level timing is owned by ``spi_monitor.py``;
the S1 model intentionally does not model CS_HOLD, SCLK edge placement, or APB
wait states.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Dict, Optional

_MODEL_PATH = (
    Path(__file__).resolve().parents[2] / "S1_spec" / "model.py"
)  # .../SPI_MASTER/S1_spec/model.py

if not _MODEL_PATH.is_file():  # pragma: no cover - environment guard
    raise RuntimeError(f"S1 reference model not found: {_MODEL_PATH}")

_SPEC = importlib.util.spec_from_file_location("spi_master_s1_model", _MODEL_PATH)
if _SPEC is None or _SPEC.loader is None:  # pragma: no cover - environment guard
    raise RuntimeError(f"cannot load S1 reference model: {_MODEL_PATH}")
_MODEL = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODEL)

SpiMasterModel = _MODEL.SpiMasterModel

REG_CTRL = _MODEL.REG_CTRL
REG_CLK_DIV = _MODEL.REG_CLK_DIV
REG_STATUS = _MODEL.REG_STATUS
REG_INT_EN = _MODEL.REG_INT_EN
REG_INT_STATUS = _MODEL.REG_INT_STATUS
REG_TX_DATA = _MODEL.REG_TX_DATA
REG_RX_DATA = _MODEL.REG_RX_DATA
REG_TX_THRESH = _MODEL.REG_TX_THRESH
REG_RX_THRESH = _MODEL.REG_RX_THRESH
REG_OFFSETS: Dict[str, int] = dict(_MODEL.REG_OFFSETS)

CTRL_ENABLE = _MODEL.CTRL_ENABLE
CTRL_MODE_SHIFT = _MODEL.CTRL_MODE_SHIFT
CTRL_LOOPBACK = _MODEL.CTRL_LOOPBACK

STATUS_BUSY = _MODEL.STATUS_BUSY
STATUS_TX_FULL = _MODEL.STATUS_TX_FULL
STATUS_TX_EMPTY = _MODEL.STATUS_TX_EMPTY
STATUS_RX_FULL = _MODEL.STATUS_RX_FULL
STATUS_RX_EMPTY = _MODEL.STATUS_RX_EMPTY
STATUS_TX_LEVEL_SHIFT = _MODEL.STATUS_TX_LEVEL_SHIFT
STATUS_RX_LEVEL_SHIFT = _MODEL.STATUS_RX_LEVEL_SHIFT
STATUS_LEVEL_MASK = _MODEL.STATUS_LEVEL_MASK

INT_TX_THRESH = _MODEL.INT_TX_THRESH
INT_RX_THRESH = _MODEL.INT_RX_THRESH
INT_TX_DONE = _MODEL.INT_TX_DONE
INT_TX_OVF = _MODEL.INT_TX_OVF
INT_RX_OVF = _MODEL.INT_RX_OVF
INT_ALL = _MODEL.INT_ALL
TX_FIFO_DEPTH = _MODEL.TX_FIFO_DEPTH
RX_FIFO_DEPTH = _MODEL.RX_FIFO_DEPTH

# Reset values from regmap.yaml; duplicated here as an independent directed
# check rather than reading them back out of the oracle.
RESET_VALUES = {
    "CTRL": 0x0000_0000,
    "CLK_DIV": 0x0000_0000,
    "STATUS": 0x0000_0014,
    "INT_EN": 0x0000_0000,
    "INT_STATUS": 0x0000_0000,
    "TX_DATA": 0x0000_0000,
    "RX_DATA": 0x0000_0000,
    "TX_THRESH": 0x0000_0000,
    "RX_THRESH": 0x0000_0001,
}


class Scoreboard:
    """Compare RTL transaction results against ``SpiMasterModel``.

    The APB driver owns model time: it calls :meth:`tick` once per PCLK edge
    while a transfer is in progress, and applies the model-side APB effect
    immediately after the access-phase edge.  Tests that wait for RTL activity
    must use ``TbEnv.wait_cycles`` / ``TbEnv.wait_until_idle`` so the model is
    advanced exactly once per PCLK.
    """

    def __init__(self, dut, model: Optional[SpiMasterModel] = None) -> None:
        self.dut = dut
        self.model = model if model is not None else SpiMasterModel()
        self.checked_reads = 0
        self.failures = 0

    # ------------------------------------------------------------------
    # Model time
    # ------------------------------------------------------------------
    def reset_model(self) -> None:
        self.model.reset()

    def tick(self, cycles: int = 1) -> None:
        self.model.tick(cycles)

    # ------------------------------------------------------------------
    # Checks
    # ------------------------------------------------------------------
    def check_read(
        self,
        addr: int,
        rdata: int,
        expected: Optional[int] = None,
        cs_n_at_sample: Optional[int] = None,
    ) -> None:
        """Check one APB read value against the model.

        For STATUS the S1 model's coarse BUSY/CS fields are excluded: F-023
        requires BUSY=1 whenever CS is low, which the model does not track
        through the RTL CS_HOLD window (G2-R8).  BUSY is checked directly
        against the ``spi_cs_n`` pin; all other STATUS bits are compared to the
        model.
        """
        addr &= 0xFFF
        self.checked_reads += 1
        if addr & 0x3:
            self._expect(rdata == 0, f"unaligned read 0x{addr:03x} returned 0x{rdata:08x}")
            return

        reg = addr & ~0x3
        if expected is None:
            expected = self.model.apb_read(addr)

        if reg == REG_STATUS:
            cs_n = (
                cs_n_at_sample
                if cs_n_at_sample is not None
                else int(self.dut.spi_cs_n.value)
            )
            busy = 1 if (rdata & STATUS_BUSY) else 0
            self._expect(
                busy == (0 if cs_n else 1),
                f"STATUS.BUSY={busy} does not follow F-023 (spi_cs_n={cs_n})",
            )
            # Compare every bit except BUSY; the model's busy is coarse.
            self._expect(
                (rdata & ~STATUS_BUSY) == (expected & ~STATUS_BUSY),
                f"STATUS mismatch: rtl=0x{rdata:08x} model=0x{expected:08x}",
            )
            return

        self._expect(
            rdata == (expected & 0xFFFF_FFFF),
            f"read 0x{addr:03x}: rtl=0x{rdata:08x} model=0x{expected:08x}",
        )

    def check_int_status(self, rdata: int) -> None:
        self._expect(
            (rdata & INT_ALL) == (self.model.int_status & INT_ALL),
            f"INT_STATUS mismatch: rtl=0x{rdata:08x} model=0x{self.model.int_status:08x}",
        )

    def check_irq(self) -> None:
        rtl_irq = int(self.dut.spi_irq.value)
        self._expect(rtl_irq == self.model.irq, f"spi_irq={rtl_irq} model={self.model.irq}")

    def check_fifo_levels(self, rdata_status: int) -> None:
        model_status = self.model.status_word()
        tx_level = (rdata_status >> STATUS_TX_LEVEL_SHIFT) & STATUS_LEVEL_MASK
        rx_level = (rdata_status >> STATUS_RX_LEVEL_SHIFT) & STATUS_LEVEL_MASK
        self._expect(
            tx_level == self.model.tx_level,
            f"TX_LEVEL={tx_level} model={self.model.tx_level}",
        )
        self._expect(
            rx_level == self.model.rx_level,
            f"RX_LEVEL={rx_level} model={self.model.rx_level}",
        )
        # Full/empty flags must match the exact model levels.
        for bit, cond, name in (
            (STATUS_TX_FULL, self.model.tx_level >= TX_FIFO_DEPTH, "TX_FULL"),
            (STATUS_TX_EMPTY, self.model.tx_level == 0, "TX_EMPTY"),
            (STATUS_RX_FULL, self.model.rx_level >= RX_FIFO_DEPTH, "RX_FULL"),
            (STATUS_RX_EMPTY, self.model.rx_level == 0, "RX_EMPTY"),
        ):
            actual = bool(rdata_status & bit)
            self._expect(actual == cond, f"{name}={actual} model={cond}")
        self._expect(
            (model_status & ~STATUS_BUSY) == (rdata_status & ~STATUS_BUSY),
            f"STATUS non-BUSY mismatch: rtl=0x{rdata_status:08x} model=0x{model_status:08x}",
        )

    def check_register_snapshot(self, actual: Dict[str, int], expected: Dict[str, int]) -> None:
        for name, value in expected.items():
            self._expect(
                actual[name] == value,
                f"{name}: rtl=0x{actual[name]:08x} expected=0x{value:08x}",
            )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _expect(self, condition: bool, message: str) -> None:
        if not condition:
            self.failures += 1
        assert condition, message
