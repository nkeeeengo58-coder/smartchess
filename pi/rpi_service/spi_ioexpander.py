"""Simple SPI IO Expander adapter.

This is a small, pluggable adapter that exposes a minimal interface:
- initialize(bus, device)
- write_byte(byte)  -- sets output pins according to bits in byte (LSB => pin0)

The implementation tries to use `spidev` if available. If not present (e.g. running on
non-RPi or in tests), it falls back to a no-op logger implementation so the rest of the
agent can run without hardware.

This module assumes a generic SPI-attached IO expander. For a real chip (e.g. MCP23S17)
you should replace the register write sequence below with the chip-specific commands.
"""
import logging
from typing import Optional

LOG = logging.getLogger("rpi.spi_ioexpander")

try:
    import spidev
except Exception:  # pragma: no cover - hardware dependent
    spidev = None


class IOExpander:
    def __init__(self, bus: int = 0, device: int = 0, max_speed_hz: int = 1000000):
        self.bus = bus
        self.device = device
        self.max_speed_hz = max_speed_hz
        self._spi = None  # type: Optional[object]
        self._last = 0
        self._init_spi()

    def _init_spi(self):
        if spidev is None:
            LOG.warning("spidev not available; IOExpander will be a no-op")
            return
        try:
            self._spi = spidev.SpiDev()
            self._spi.open(self.bus, self.device)
            self._spi.max_speed_hz = self.max_speed_hz
            LOG.info("Opened SPI bus=%s device=%s speed=%s", self.bus, self.device, self.max_speed_hz)
            # Optional: configure mode, bits_per_word etc. depending on chip
            # self._spi.mode = 0
        except Exception:
            LOG.exception("Failed to open spidev; IOExpander disabled")
            self._spi = None

    def write_byte(self, v: int) -> bool:
        """Write an 8-bit value to the IO expander outputs.

        Returns True on success (or simulated success when spidev not present).
        """
        v = int(v) & 0xFF
        LOG.debug("IOExpander.write_byte: 0x%02x", v)
        # If no spi backend, just log and pretend success.
        if self._spi is None:
            LOG.info("(noop) would write 0x%02x to IO expander", v)
            self._last = v
            return True

        try:
            # Generic: send single byte. Real chips need register address + data.
            # Example for MCP23S17 would require opcode and register addressing.
            self._spi.xfer2([v])
            self._last = v
            return True
        except Exception:
            LOG.exception("SPI write failed")
            return False

    def get_last(self) -> int:
        return self._last


# module-level singleton for convenience
_GLOBAL: Optional[IOExpander] = None


def get_global(bus: int = 0, device: int = 0, max_speed_hz: int = 1000000) -> IOExpander:
    global _GLOBAL
    if _GLOBAL is None:
        _GLOBAL = IOExpander(bus=bus, device=device, max_speed_hz=max_speed_hz)
    return _GLOBAL
