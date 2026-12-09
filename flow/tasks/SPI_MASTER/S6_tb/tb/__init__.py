"""SPI_MASTER cocotb testbench package (S6 Phase 2a)."""

from .coverage_model import COVERAGE, CoverageModel
from .scoreboard import Scoreboard
from .spi_monitor import SpiBurst, SpiFrame, SpiMonitor
from .spi_slave import SpiSlave
from .tb_env import TbEnv

__all__ = [
    "COVERAGE",
    "CoverageModel",
    "Scoreboard",
    "SpiBurst",
    "SpiFrame",
    "SpiMonitor",
    "SpiSlave",
    "TbEnv",
]
