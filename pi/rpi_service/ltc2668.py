"""LTC2668 16-channel DAC driver with SoftSpan support.

This module provides low-level SPI communication with the LTC2668 DAC.
By default, SPI is disabled (dry-run mode). Set environment variable
LTC2668_ENABLE_SPI=1 to enable actual hardware communication.

Reference: docs/02_specs/LTC2668/LTC2668_DataSheet.md
"""

from typing import Optional, List
import ctypes
import fcntl
import logging
import os

# ---------------------------------------------------------------------------
# Linux SPI_IOC_MESSAGE(n) batch-transfer helpers
# ---------------------------------------------------------------------------
class _SpiIocTransfer(ctypes.Structure):  # pragma: no cover
    """Maps to struct spi_ioc_transfer (32 bytes on 64-bit Linux)."""
    _fields_ = [
        ("tx_buf",        ctypes.c_uint64),
        ("rx_buf",        ctypes.c_uint64),
        ("len",           ctypes.c_uint32),
        ("speed_hz",      ctypes.c_uint32),
        ("delay_usecs",   ctypes.c_uint16),
        ("bits_per_word", ctypes.c_uint8),
        ("cs_change",     ctypes.c_uint8),
        ("tx_nbits",      ctypes.c_uint8),
        ("rx_nbits",      ctypes.c_uint8),
        ("pad",           ctypes.c_uint16),
    ]

_SPI_IOC_MAGIC = ord('k')  # 0x6B
_SIZEOF_SPI_XFER = ctypes.sizeof(_SpiIocTransfer)  # 32 on 64-bit


def _spi_ioc_message_nr(n: int) -> int:
    """Return SPI_IOC_MESSAGE(n) ioctl number.

    SPI_IOC_MESSAGE(n) = _IOW('k', 0, char[n * sizeof(spi_ioc_transfer)])
                       = (1<<30) | (size<<16) | ('k'<<8) | 0
    """
    size = _SIZEOF_SPI_XFER * n
    return (1 << 30) | ((size & 0x3FFF) << 16) | (_SPI_IOC_MAGIC << 8) | 0

LOG = logging.getLogger("ichecker.rpi_service.ltc2668")

# -----------------------------------------------------------------------------
# SoftSpan Codes (Table 29.1)
# -----------------------------------------------------------------------------
SPAN_0_5V = 0b000     # 0 ~ 5V   (unipolar)
SPAN_0_10V = 0b001    # 0 ~ 10V  (unipolar)
SPAN_PM2V5 = 0b010    # ±2.5V   (bipolar)
SPAN_PM5V = 0b011     # ±5V     (bipolar)
SPAN_PM10V = 0b100    # ±10V    (bipolar)

# -----------------------------------------------------------------------------
# SPI Command Codes (Table 21.1)
# -----------------------------------------------------------------------------
CMD_WRITE_CODE = 0b0000       # Write code to specific DAC n
CMD_WRITE_ALL_CODE = 0b1000   # Write code to all DACs
CMD_WRITE_SPAN = 0b0110       # Write span to specific DAC n
CMD_WRITE_ALL_SPAN = 0b1110   # Write span to all DACs
CMD_UPDATE = 0b0001           # Update specific DAC n (power on)
CMD_UPDATE_ALL = 0b1001       # Update all DACs (power on)
CMD_WRITE_UPDATE = 0b0011     # Write + Update specific DAC n
CMD_WRITE_UPDATE_ALL = 0b0010 # Write + Update all DACs
CMD_WRITE_ALL_UPDATE_ALL = 0b1010  # Write all + Update all
CMD_POWER_DOWN = 0b0100       # Power down specific DAC
CMD_POWER_DOWN_ALL = 0b0101   # Power down entire chip
CMD_MUX = 0b1011              # Monitor MUX control
CMD_TOGGLE_SEL = 0b1100       # Toggle select
CMD_GLOBAL_TOGGLE = 0b1101    # Global toggle
CMD_CONFIG = 0b0111           # Config (reference/thermal)
CMD_NOP = 0b1111              # No operation


class LTC2668:
    """LTC2668 DAC driver with dry-run safety semantics.
    
    SPI is only opened when LTC2668_ENABLE_SPI=1 environment variable is set.
    All errors are logged but do not raise exceptions (fail-safe).
    """
    
    NUM_CHANNELS = 16
    
    def __init__(
        self,
        bus: Optional[int] = None,
        device: Optional[int] = None,
        max_speed_hz: int = int(os.environ.get("LTC2668_SPI_SPEED_HZ", "20000000")),
    ):
        """Initialize LTC2668 driver.
        
        Args:
            bus: SPI bus number (default from env LTC2668_SPI_BUS or 0)
            device: SPI device number (default from env LTC2668_SPI_DEVICE or 0)
            max_speed_hz: SPI clock [Hz] (env LTC2668_SPI_SPEED_HZ, default 20 MHz).
                          LTC2668 supports up to 50 MHz. Increase for shorter loop time.
        """
        self._bus = bus if bus is not None else int(os.environ.get("LTC2668_SPI_BUS", "0"))
        self._device = device if device is not None else int(os.environ.get("LTC2668_SPI_DEVICE", "0"))
        self._max_speed_hz = max_speed_hz
        self._spi = None
        self._spi_enabled = False
        self._raw_fd: Optional[int] = None  # second fd for SPI_IOC_MESSAGE batch transfers
        
        # Channel span configuration cache
        self._span_config: List[int] = [SPAN_PM10V] * self.NUM_CHANNELS
        
        # Try to open SPI if enabled
        self._try_open_spi()
    
    def _try_open_spi(self) -> bool:
        """Try to open SPI if LTC2668_ENABLE_SPI=1.
        
        Returns:
            True if SPI was successfully opened, False otherwise.
        """
        enable_spi = os.environ.get("LTC2668_ENABLE_SPI", "0")
        if enable_spi != "1":
            LOG.info("LTC2668 SPI disabled (set LTC2668_ENABLE_SPI=1 to enable)")
            self._spi_enabled = False
            return False
        
        try:
            import spidev
            self._spi = spidev.SpiDev()
            self._spi.open(self._bus, self._device)
            self._spi.max_speed_hz = self._max_speed_hz
            self._spi.mode = 0  # CPOL=0, CPHA=0
            self._spi.bits_per_word = 8
            self._spi_enabled = True
            LOG.info(
                f"LTC2668 SPI opened on bus={self._bus}, device={self._device}, "
                f"speed={self._max_speed_hz // 1_000_000} MHz"
            )
            # Open a second raw fd for SPI_IOC_MESSAGE(n) batch transfers.
            # SPI allows multiple opens; each fd has independent settings but
            # speed_hz=0 / bits_per_word=0 in the transfer struct inherits the
            # device-level defaults already applied above via spidev.
            try:
                dev_path = f"/dev/spidev{self._bus}.{self._device}"
                self._raw_fd = os.open(dev_path, os.O_RDWR)
                LOG.debug(f"LTC2668 raw fd opened ({dev_path}) for batch SPI")
            except Exception as e:
                LOG.warning(f"LTC2668 could not open raw SPI fd (batch disabled): {e}")
                self._raw_fd = None
            return True
        except ImportError:
            LOG.warning("spidev module not available - LTC2668 running in simulation mode")
            self._spi_enabled = False
            return False
        except Exception as e:
            LOG.exception(f"Failed to open SPI: {e}")
            self._spi_enabled = False
            return False
    
    def close(self):
        """Close SPI connection."""
        if self._raw_fd is not None:
            try:
                os.close(self._raw_fd)
            except Exception:
                pass
            self._raw_fd = None
        if self._spi is not None:
            try:
                self._spi.close()
            except Exception as e:
                LOG.warning(f"Error closing SPI: {e}")
            self._spi = None
        self._spi_enabled = False
    
    @property
    def is_spi_enabled(self) -> bool:
        """Returns True if SPI hardware is active."""
        return self._spi_enabled
    
    @property
    def bus(self) -> int:
        """SPI bus number."""
        return self._bus
    
    @property
    def device(self) -> int:
        """SPI device number."""
        return self._device
    
    def _transfer(self, data: List[int]) -> bool:
        """Transfer data over SPI.
        
        Args:
            data: List of bytes to send (3 or 4 bytes for 24/32-bit transfer)
            
        Returns:
            True if transfer succeeded, False otherwise.
        """
        if not self._spi_enabled or self._spi is None:
            return False
        
        try:
            self._spi.xfer2(data)
            return True
        except Exception as e:
            LOG.exception(f"SPI transfer failed: {e}")
            self._spi_enabled = False
            return False
    
    def _build_command(self, cmd: int, address: int, data: int) -> List[int]:
        """Build 24-bit SPI command.
        
        Args:
            cmd: 4-bit command code (C3-C0)
            address: 4-bit DAC address (A3-A0)
            data: 16-bit data
            
        Returns:
            List of 3 bytes for SPI transfer.
        """
        # [C3C2C1C0 A3A2A1A0] [D15-D8] [D7-D0]
        byte0 = ((cmd & 0x0F) << 4) | (address & 0x0F)
        byte1 = (data >> 8) & 0xFF
        byte2 = data & 0xFF
        return [byte0, byte1, byte2]
    
    def configure_span(self, channel: int, span_code: int) -> bool:
        """Configure output span for a channel.
        
        Args:
            channel: DAC channel (0-15)
            span_code: Span code (SPAN_0_5V, SPAN_0_10V, SPAN_PM2V5, SPAN_PM5V, SPAN_PM10V)
            
        Returns:
            True if successful, False otherwise.
        """
        if not 0 <= channel < self.NUM_CHANNELS:
            LOG.warning(f"Invalid channel {channel}")
            return False
        
        self._span_config[channel] = span_code
        
        # Write span to channel (CMD=0110, data[3:0] = span code)
        cmd_data = self._build_command(CMD_WRITE_SPAN, channel, span_code & 0x07)
        return self._transfer(cmd_data)
    
    def configure_spans_batch(self, spans: List[int]) -> bool:
        """Configure spans for multiple channels.
        
        Args:
            spans: List of span codes indexed by channel number.
                   Length should equal number of channels to configure.
                   
        Returns:
            True if all successful, False if any failed.
        """
        success = True
        for ch, span in enumerate(spans):
            if ch >= self.NUM_CHANNELS:
                break
            if not self.configure_span(ch, span):
                success = False
        return success
    
    def write_code(self, channel: int, code: int, update: bool = True) -> bool:
        """Write DAC code to a channel.
        
        Args:
            channel: DAC channel (0-15)
            code: 16-bit DAC code (0-65535)
            update: If True, also update the DAC output immediately.
            
        Returns:
            True if successful, False otherwise.
        """
        if not 0 <= channel < self.NUM_CHANNELS:
            LOG.warning(f"Invalid channel {channel}")
            return False
        
        code = max(0, min(65535, int(code)))
        
        cmd = CMD_WRITE_UPDATE if update else CMD_WRITE_CODE
        cmd_data = self._build_command(cmd, channel, code)
        return self._transfer(cmd_data)
    
    def write_codes_batch(self, codes: List[int], update: bool = True) -> bool:
        """Write DAC codes to multiple channels.
        
        Args:
            codes: List of 16-bit codes indexed by channel number.
            update: If True, update each DAC output immediately.
            
        Returns:
            True if all successful, False if any failed.
        """
        success = True
        for ch, code in enumerate(codes):
            if ch >= self.NUM_CHANNELS:
                break
            if not self.write_code(ch, code, update):
                success = False
        return success
    
    def update_all(self) -> bool:
        """Update all DAC outputs from their input registers.
        
        Returns:
            True if successful, False otherwise.
        """
        cmd_data = self._build_command(CMD_UPDATE_ALL, 0, 0)
        return self._transfer(cmd_data)

    def write_all_atomic(
        self,
        codes: List[int],
        channels: Optional[List[int]] = None,
    ) -> bool:
        """Write DAC codes to multiple channels and trigger update in ONE ioctl call.

        Combines len(channels) × CMD_WRITE_CODE + 1 × CMD_UPDATE_ALL into a
        single ``SPI_IOC_MESSAGE(n)`` ioctl, reducing kernel round-trips from
        N+1 down to 1.  This is the key optimisation for achieving ≤25 µs
        update cycles.

        Each 24-bit command needs its own CS assertion; ``cs_change=1`` is set
        on all but the final transfer so the LTC2668 latches each word.

        Args:
            codes: 16-bit DAC codes to write (one per channel entry).
            channels: Channel indices (0-based).  If None, uses
                      ``[0, 1, …, len(codes)-1]``.

        Returns:
            True on success, False on error (falls back to individual writes
            in the caller).
        """
        if self._raw_fd is None or not self._spi_enabled:
            return False

        if channels is None:
            channels = list(range(len(codes)))

        n_writes = len(channels)
        if n_writes == 0:
            return True
        n_total = n_writes + 1  # writes + update_all

        # Build raw 3-byte command buffers (must outlive the ioctl call).
        raw_bufs: List[ctypes.Array] = []
        for ch, code in zip(channels, codes):
            code = max(0, min(65535, int(code)))
            raw_bufs.append(
                ctypes.create_string_buffer(
                    bytes(self._build_command(CMD_WRITE_CODE, ch, code))
                )
            )
        raw_bufs.append(
            ctypes.create_string_buffer(
                bytes(self._build_command(CMD_UPDATE_ALL, 0, 0))
            )
        )

        # Populate spi_ioc_transfer array.
        xfer_array = (_SpiIocTransfer * n_total)()
        for i, cbuf in enumerate(raw_bufs):
            xfer_array[i].tx_buf        = ctypes.addressof(cbuf)
            xfer_array[i].rx_buf        = 0
            xfer_array[i].len           = 3   # 24-bit command
            xfer_array[i].speed_hz      = 0   # inherit device default
            xfer_array[i].delay_usecs   = 0
            xfer_array[i].bits_per_word = 0   # inherit device default
            # cs_change=1: deassert+reassert CS after each word so LTC2668
            # latches the command on the CS rising edge.
            # Last transfer uses cs_change=0 (CS deasserts naturally).
            xfer_array[i].cs_change     = 1 if i < n_total - 1 else 0
            xfer_array[i].tx_nbits      = 0
            xfer_array[i].rx_nbits      = 0
            xfer_array[i].pad           = 0

        ioctl_nr = _spi_ioc_message_nr(n_total)
        try:
            fcntl.ioctl(self._raw_fd, ioctl_nr, xfer_array)
            return True
        except OSError as e:
            LOG.warning(f"SPI write_all_atomic failed (ioctl nr=0x{ioctl_nr:08X}): {e}")
            return False

    def power_down(self, channel: int) -> bool:
        """Power down a specific DAC channel.
        
        Args:
            channel: DAC channel (0-15)
            
        Returns:
            True if successful, False otherwise.
        """
        if not 0 <= channel < self.NUM_CHANNELS:
            return False
        cmd_data = self._build_command(CMD_POWER_DOWN, channel, 0)
        return self._transfer(cmd_data)
    
    def power_down_all(self) -> bool:
        """Power down all DAC channels.
        
        Returns:
            True if successful, False otherwise.
        """
        cmd_data = self._build_command(CMD_POWER_DOWN_ALL, 0, 0)
        return self._transfer(cmd_data)
    
    # -------------------------------------------------------------------------
    # Voltage-to-code conversion utilities
    # -------------------------------------------------------------------------
    
    @staticmethod
    def voltage_to_code_unipolar(voltage: float, v_max: float = 10.0) -> int:
        """Convert voltage to DAC code for unipolar range (0 to v_max).
        
        Args:
            voltage: Desired output voltage (0 to v_max)
            v_max: Full scale voltage (5V or 10V)
            
        Returns:
            16-bit DAC code (0-65535)
        """
        voltage = max(0.0, min(v_max, voltage))
        code = int((voltage / v_max) * 65535)
        return max(0, min(65535, code))
    
    @staticmethod
    def voltage_to_code_bipolar(voltage: float, v_max: float = 10.0) -> int:
        """Convert voltage to DAC code for bipolar range (-v_max to +v_max).
        
        For bipolar ranges:
        VOUT = ((CODE / 2^(N-1)) - 1) * v_max
        So: CODE = (VOUT / v_max + 1) * 2^(N-1)
        
        Args:
            voltage: Desired output voltage (-v_max to +v_max)
            v_max: Full scale voltage (2.5V, 5V, or 10V)
            
        Returns:
            16-bit DAC code (0-65535)
        """
        voltage = max(-v_max, min(v_max, voltage))
        # CODE = (V/Vmax + 1) * 32768
        code = int((voltage / v_max + 1.0) * 32768)
        return max(0, min(65535, code))
