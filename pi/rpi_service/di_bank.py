"""DI bank skeleton: pending / apply management.

This module keeps a pending di_byte and applies it. When running on the RPi
with an IO expander attached over I2C, applying will write the byte to the
expander. The I2C adapter is optional: if `smbus2` is not available the
module will skip hardware writes and continue (useful for testing).
"""
import logging

LOG = logging.getLogger("rpi.di")

_PENDING = 0
_CURRENT = 0
_LUNA_PENDING = 0
_LUNA_CURRENT = 0
_GAIA_PENDING = 0
_GAIA_CURRENT = 0

try:
    # Use the I2C IO expander helper by default on this repo/hardware.
    # The helper uses smbus2; if it's not available the helper will raise
    # at runtime and we keep _get_ioexpander as None to allow dry-run.
    from .ioexpander_i2c import IOExpanderI2C

    _GLOBAL_IE = None
    _GLOBAL_IE_SWITCH = None  # Separate expander for switch inputs
    _GLOBAL_IE_I2C0_EXP1 = None
    _GLOBAL_IE_I2C0_EXP2 = None

    def _env_int(name: str, default: int) -> int:
        try:
            raw = __import__("os").environ.get(name)
            if raw is None:
                return int(default)
            return int(str(raw), 0)
        except Exception:
            return int(default)

    def _get_ioexpander():
        """Return a module-global IOExpanderI2C singleton for LED output.

        This mirrors the previous spi_ioexpander.get_global() convenience so
        the rest of the code can remain unchanged.
        """
        global _GLOBAL_IE
        if _GLOBAL_IE is None:
            try:
                # Allow overriding the expander address and I2C bus via env vars
                import os

                addr_str = os.environ.get("SMARTCHECKER_IOEXPANDER_ADDR", None)
                if addr_str:
                    try:
                        addr = int(addr_str, 0)
                    except Exception:
                            addr = 0x23
                else:
                        # Default to 0x23 per IOExpender.md (IO Expander #1 for PWM/outputs)
                        addr = 0x23

                bus_str = os.environ.get("SMARTCHECKER_IOEXPANDER_BUS", None)
                if bus_str:
                    try:
                        bus = int(bus_str, 0)
                    except Exception:
                        bus = 0
                else:
                    # Default to I2C bus 1 for the main expander (common on RPi)
                    bus = 1

                _GLOBAL_IE = IOExpanderI2C(bus=bus, addr=addr)
            except Exception:
                # Do not cache None: allow retry on next call.
                # (If I2C bus is not ready at service startup, the next call
                # will reattempt initialization once the bus becomes available.)
                return None
        return _GLOBAL_IE

    def _get_switch_ioexpander():
        """Return a module-global IOExpanderI2C singleton for MFDI monitor.

        Keep a dedicated switch env override, but default to the same
        expander settings used by IOO writes so IOI/IOO observe one source.
        """
        global _GLOBAL_IE_SWITCH
        if _GLOBAL_IE_SWITCH is None:
            try:
                import os

                # Allow dedicated switch override; otherwise follow IOO address
                addr_str = os.environ.get("SMARTCHECKER_SWITCH_IOEXPANDER_ADDR", None)
                if not addr_str:
                    addr_str = os.environ.get("SMARTCHECKER_IOEXPANDER_ADDR", None)
                if addr_str:
                    try:
                        addr = int(addr_str, 0)
                    except Exception:
                        addr = 0x23
                else:
                    # Default to 0x23 (same fallback as IOO side)
                    addr = 0x23

                # Allow dedicated switch override; otherwise follow IOO bus
                bus_str = os.environ.get("SMARTCHECKER_SWITCH_IOEXPANDER_BUS", None)
                if not bus_str:
                    bus_str = os.environ.get("SMARTCHECKER_IOEXPANDER_BUS", None)
                if bus_str:
                    try:
                        bus = int(bus_str, 0)
                    except Exception:
                        bus = 1
                else:
                    # Default to I2C bus 1 (same fallback as IOO side)
                    bus = 1

                _GLOBAL_IE_SWITCH = IOExpanderI2C(bus=bus, addr=addr)
            except Exception:
                # Do not cache None: allow retry on next call.
                return None
        return _GLOBAL_IE_SWITCH

    def _get_i2c0_exp1_ioexpander():
        """Return monitor expander singleton for I2C0 IO Expander #1 (PWM)."""
        global _GLOBAL_IE_I2C0_EXP1
        if _GLOBAL_IE_I2C0_EXP1 is None:
            try:
                bus = _env_int("SMARTCHECKER_I2C0_BUS", _env_int("SMARTCHECKER_IOEXPANDER_BUS", 1))
                addr = _env_int("SMARTCHECKER_I2C0_EXP1_ADDR", 0x20)
                _GLOBAL_IE_I2C0_EXP1 = IOExpanderI2C(bus=bus, addr=addr)
            except Exception:
                # Do not cache None: allow retry on next call.
                return None
        return _GLOBAL_IE_I2C0_EXP1

    def _get_i2c0_exp2_ioexpander():
        """Return monitor expander singleton for I2C0 IO Expander #2 (DO)."""
        global _GLOBAL_IE_I2C0_EXP2
        if _GLOBAL_IE_I2C0_EXP2 is None:
            try:
                bus = _env_int("SMARTCHECKER_I2C0_BUS", _env_int("SMARTCHECKER_IOEXPANDER_BUS", 1))
                addr = _env_int("SMARTCHECKER_I2C0_EXP2_ADDR", 0x22)
                _GLOBAL_IE_I2C0_EXP2 = IOExpanderI2C(bus=bus, addr=addr)
            except Exception:
                # Do not cache None: allow retry on next call.
                return None
        return _GLOBAL_IE_I2C0_EXP2
except Exception:  # pragma: no cover - optional hardware
    _get_ioexpander = None
    _get_switch_ioexpander = None
    _get_i2c0_exp1_ioexpander = None
    _get_i2c0_exp2_ioexpander = None


def set_pending(di_byte: int):
    """Set pending DI outputs (logical CH1-CH4 as low nibble).

    Stores the pending value but does not write to hardware until apply_pending
    is called.
    """
    global _PENDING
    try:
        _PENDING = int(di_byte) & 0x0F
        LOG.info("DI pending set to %d", _PENDING)
    except Exception:
        LOG.exception("Invalid di_byte")


def set_luna_pending(luna_byte: int):
    """Set pending LUNA DI outputs (BTA/MCA/VACON*/SC*/FU* as low 5 bits).

    Bit mapping (logical -> IO expander port0):
    - bit0: BTA   -> I/O0
    - bit1: MCA   -> I/O1
    - bit2: VACON*-> I/O2
    - bit3: SC*   -> I/O3
    - bit4: FU*   -> I/O4
    """
    global _LUNA_PENDING
    try:
        _LUNA_PENDING = int(luna_byte) & 0x1F
        LOG.info("LUNA DI pending set to %d", _LUNA_PENDING)
    except Exception:
        LOG.exception("Invalid luna_byte")


def set_gaia_pending(gaia_byte: int):
    """Set pending GAIA DI outputs (CUV*/PUV*/FANFLT* as low 3 bits).

    Bit mapping (logical -> IO expander port1):
    - bit0: CUV*   -> I/O8
    - bit1: PUV*   -> I/O9
    - bit2: FANFLT*-> I/O10
    """
    global _GAIA_PENDING
    try:
        _GAIA_PENDING = int(gaia_byte) & 0x07
        LOG.info("GAIA DI pending set to %d", _GAIA_PENDING)
    except Exception:
        LOG.exception("Invalid gaia_byte")


def _apply_output_state(ie) -> bool:
    """Apply combined output state for LUNA/GAIA DI and MFDI outputs."""
    try:
        # Mixed directions:
        # - Port0 bits0..4 output for LUNA DI, bits5..7 input
        # - Port1 bits0..2 output for GAIA DI, bit3 input for monitor, bits4..7 output for MFDI
        if hasattr(ie, 'set_port_direction'):
            p0_ok = ie.set_port_direction(0, 0xE0)
            p1_ok = ie.set_port_direction(1, 0x08)
            LOG.debug("Set expander directions p0[4:0]=out p0[7:5]=in p1[2:0]=out p1[3]=in p1[7:4]=out -> %s/%s", p0_ok, p1_ok)
        elif hasattr(ie, 'set_all_ports_output'):
            out_ok = ie.set_all_ports_output()
            LOG.debug("Fallback set all ports output -> %s", out_ok)

        p0_out = _LUNA_CURRENT & 0x1F
        p1_out = ((_CURRENT & 0x0F) << 4) | (_GAIA_CURRENT & 0x07)

        if hasattr(ie, 'write_output_ports'):
            return bool(ie.write_output_ports(p0_out, p1_out))

        # Legacy fallback can only update port0
        LOG.warning("write_output_ports unavailable; only LUNA DI (port0) will be updated")
        return bool(ie.write_byte(p0_out))
    except Exception:
        LOG.exception("Failed to apply combined output state")
        return False


def apply_pending() -> bool:
    """Apply the pending DI byte.

    This updates the in-memory current state and attempts to write the byte to
    the IO expander (I2C) if one is available. Returns True on success, False
    if the hardware write failed.
    """
    global _PENDING, _CURRENT
    try:
        _CURRENT = _PENDING
        LOG.info("Applying pending DI: %d", _CURRENT)

        if _get_ioexpander is None:
            LOG.debug("No IO expander backend available; skipping hardware write")
            return True

        ie = _get_ioexpander()
        ok = _apply_output_state(ie)
        if not ok:
            LOG.error("IO expander write failed for byte %d", _CURRENT)
            return False

        LOG.info("IO expander updated with 0x%02x", _CURRENT)
        return True
    except Exception:
        LOG.exception("apply_pending failed")
        return False


def apply_luna_pending() -> bool:
    """Apply pending LUNA DI byte to IO0..IO4 outputs."""
    global _LUNA_PENDING, _LUNA_CURRENT
    try:
        _LUNA_CURRENT = _LUNA_PENDING
        LOG.info("Applying pending LUNA DI: %d", _LUNA_CURRENT)

        if _get_ioexpander is None:
            LOG.debug("No IO expander backend available; skipping hardware write")
            return True

        ie = _get_ioexpander()
        ok = _apply_output_state(ie)
        if not ok:
            LOG.error("IO expander write failed for LUNA byte %d", _LUNA_CURRENT)
            return False

        LOG.info("IO expander updated LUNA DI with 0x%02x", _LUNA_CURRENT)
        return True
    except Exception:
        LOG.exception("apply_luna_pending failed")
        return False


def apply_gaia_pending() -> bool:
    """Apply pending GAIA DI byte to IO8..IO10 outputs."""
    global _GAIA_PENDING, _GAIA_CURRENT
    try:
        _GAIA_CURRENT = _GAIA_PENDING
        LOG.info("Applying pending GAIA DI: %d", _GAIA_CURRENT)

        if _get_ioexpander is None:
            LOG.debug("No IO expander backend available; skipping hardware write")
            return True

        ie = _get_ioexpander()
        ok = _apply_output_state(ie)
        if not ok:
            LOG.error("IO expander write failed for GAIA byte %d", _GAIA_CURRENT)
            return False

        LOG.info("IO expander updated GAIA DI with 0x%02x", _GAIA_CURRENT)
        return True
    except Exception:
        LOG.exception("apply_gaia_pending failed")
        return False


def get_state() -> int:
    return _CURRENT


def get_luna_state() -> int:
    return _LUNA_CURRENT


def get_gaia_state() -> int:
    return _GAIA_CURRENT


def read_switch_inputs() -> int:
    """Read logical MFDI byte (CH1..CH4) from IO12..IO15.

    Physical mapping:
    - CH1..CH4 -> IO12..IO15 -> port1 bits4..7

    Returns a low-nibble logical value where bit0..bit3 are CH1..CH4.
    """
    try:
        if _get_switch_ioexpander is None:
            LOG.debug("No switch IO expander backend available; returning 0x00")
            return 0x00
        
        ie = _get_switch_ioexpander()
        if ie is None:
            LOG.debug("Switch IO expander not initialized; returning 0x00")
            return 0x00
        
        # Read all 16 bits from IO expander (0x23 by default)
        raw_value = ie.read_inputs()
        LOG.debug("Raw MFDI IO expander inputs: 0x%04x", raw_value)

        high = (raw_value >> 8) & 0xFF
        logical = (high >> 4) & 0x0F
        LOG.debug("MFDI raw high byte (reg1): 0x%02x -> logical: 0x%02x", high, logical)

        return logical
    except Exception:
        LOG.exception("Failed to read switch inputs")
        return 0x00


def read_mfdo_raw() -> int:
    """Read the raw MFDO byte from the main IO expander (addr 0x23).

    The main IO expander presents 16 input bits; the high byte (bits 8-15)
    contains the MFDO register (register 0x01 on the device). Return the
    high byte as an integer 0-255. If the expander is not available or an
    error occurs, return 0xFF to indicate 'all high' / unavailable state.
    """
    try:
        if _get_ioexpander is None:
            LOG.debug("No main IO expander backend available; returning 0xFF")
            return 0xFF

        ie = _get_ioexpander()
        if ie is None:
            LOG.debug("Main IO expander not initialized; returning 0xFF")
            return 0xFF

        # Keep mixed direction on port1: bits0..2 output (GAIA DI), bit3 input,
        # bits4..7 output (MFDI CH1..CH4 on IO12..IO15).
        try:
            if hasattr(ie, 'set_port_direction'):
                ie.set_port_direction(1, 0x08)
        except Exception:
            LOG.debug("Failed to force port1 input before MFDO read")

        raw_value = ie.read_inputs()
        LOG.debug("Raw main IO expander inputs (0x23): 0x%04x", raw_value)

        high = (raw_value >> 8) & 0xFF
        return high
    except Exception:
        LOG.exception("Failed to read mfdo raw from main IO expander")
        return 0xFF


def read_i2c0_exp1_raw() -> int:
    """Read raw 16-bit input image from I2C0 IO Expander #1.

    Returns 0xFFFF when unavailable so active-low signals stay OFF in GUI.
    """
    try:
        if _get_i2c0_exp1_ioexpander is None:
            return 0xFFFF
        ie = _get_i2c0_exp1_ioexpander()
        if ie is None:
            return 0xFFFF
        return int(ie.read_inputs()) & 0xFFFF
    except Exception:
        LOG.exception("Failed to read i2c0 expander #1 raw")
        return 0xFFFF


def read_i2c0_exp2_raw() -> int:
    """Read raw 16-bit input image from I2C0 IO Expander #2.

    Returns 0xFFFF when unavailable so active-low signals stay OFF in GUI.
    """
    try:
        if _get_i2c0_exp2_ioexpander is None:
            return 0xFFFF
        ie = _get_i2c0_exp2_ioexpander()
        if ie is None:
            return 0xFFFF
        return int(ie.read_inputs()) & 0xFFFF
    except Exception:
        LOG.exception("Failed to read i2c0 expander #2 raw")
        return 0xFFFF


def reset_i2c1_bus() -> bool:
    """Reset the I2C1 bus (for IO Expander #3 / MFDI recovery)."""
    try:
        if _get_switch_ioexpander is None:
            LOG.debug("I2C1 reset: no switch IO expander backend available (dry-run)")
            return True

        ie = _get_switch_ioexpander()
        if ie is None:
            LOG.debug("I2C1 reset: switch IO expander not initialized")
            return True

        LOG.info("Resetting I2C1 bus (IO Expander #3 at 0x23)...")
        ok = ie.reset_bus()
        if ok:
            LOG.info("I2C1 bus reset successful")
        else:
            LOG.warning("I2C1 bus reset returned False")
        return ok
    except Exception:
        LOG.exception("Failed to reset I2C1 bus")
        return False


def get_i2c1_health() -> bool:
    """Check if I2C1 bus is healthy and responsive."""
    try:
        if _get_switch_ioexpander is None:
            return True

        ie = _get_switch_ioexpander()
        if ie is None:
            return False

        return bool(ie.is_available())
    except Exception:
        LOG.exception("I2C1 health check failed")
        return False


def get_i2c1_status() -> dict:
    """Get detailed I2C1 status for monitoring."""
    status = {
        "healthy": False,
        "mfdi_readable": False,
        "last_error": None,
    }

    try:
        if _get_switch_ioexpander is None:
            status["healthy"] = True
            return status

        ie = _get_switch_ioexpander()
        if ie is None:
            status["last_error"] = "switch IO expander not initialized"
            return status

        status["healthy"] = bool(ie.is_available())
        if status["healthy"]:
            try:
                ie.read_inputs()
                status["mfdi_readable"] = True
            except Exception as e:
                status["last_error"] = str(e)
        else:
            status["last_error"] = "I2C1 bus not responsive"
    except Exception as e:
        LOG.exception("Error getting I2C1 status")
        status["last_error"] = str(e)

    return status


def reapply_current_outputs() -> bool:
    """Re-apply cached current outputs to IO expander without changing pending.

    Useful when the checker board/expander is power-cycled while the RPi
    service keeps running: software state is already known, but hardware may
    have returned to Hi-Z defaults.
    """
    try:
        if _get_ioexpander is None:
            LOG.debug("No IO expander backend available; skipping reapply")
            return True

        ie = _get_ioexpander()
        if ie is None:
            LOG.debug("Main IO expander not initialized; reapply skipped")
            return False

        ok = _apply_output_state(ie)
        if ok:
            LOG.info(
                "Reapplied current outputs (di=0x%02x luna=0x%02x gaia=0x%02x)",
                _CURRENT,
                _LUNA_CURRENT,
                _GAIA_CURRENT,
            )
        else:
            LOG.warning("Failed to reapply current outputs to IO expander")
        return bool(ok)
    except Exception:
        LOG.exception("reapply_current_outputs failed")
        return False
