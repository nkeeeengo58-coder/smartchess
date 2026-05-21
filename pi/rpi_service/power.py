"""PW_EN control helper (BCM GPIO22 by default).

This module controls the `PW_EN` request signal used to tell the inverter
to enable/disable its internal power stage. It does NOT switch the Raspberry
Pi's power or mains power; it only drives the inverter's enable input signal.

Uses RPi.GPIO when available, otherwise runs in a safe dry-run mode for
development on non-RPi systems.
"""
from typing import Optional
import os
import logging

LOG = logging.getLogger("rpi.power")

_gpio = None
_gpio_available = False
_pin: Optional[int] = None
_state = False

# Default pin (BCM)
_pin = int(os.environ.get("SMARTCHECKER_PW_EN_PIN", "22"))

try:
    import RPi.GPIO as GPIO
    _gpio = GPIO
    _gpio_available = True
    LOG.info("RPi.GPIO available for power control")
except Exception:
    _gpio = None
    _gpio_available = False
    LOG.info("RPi.GPIO not available — power control running in dry-run mode")


def _ensure_setup():
    global _gpio, _gpio_available, _pin
    if not _gpio_available:
        return
    try:
        # Ensure BCM mode and pin configured as output
        _gpio.setmode(_gpio.BCM)
        _gpio.setup(_pin, _gpio.OUT, initial=_gpio.LOW)
    except Exception:
        LOG.exception("Failed to setup GPIO for power control")


def set_power(on: bool) -> bool:
    """Set power line: True => ON, False => OFF.

    Returns True on success (or dry-run simulated success).
    """
    global _state, _gpio_available, _gpio, _pin
    _state = bool(on)
    if not _gpio_available:
        LOG.info("(dry-run) set_power -> %s", _state)
        return True
    try:
        _ensure_setup()
        val = _gpio.HIGH if _state else _gpio.LOW
        _gpio.output(_pin, val)
        LOG.info("Set PW_EN pin %s -> %s", _pin, _state)
        return True
    except Exception:
        LOG.exception("Failed to set power pin")
        return False


def get_power() -> bool:
    """Return current cached power state (boolean).

    Note: when running with real GPIO, this returns the last-set state
    tracked by this module.
    """
    return bool(_state)


def cleanup():
    global _gpio_available, _gpio, _pin
    if not _gpio_available:
        return
    try:
        _gpio.output(_pin, _gpio.LOW)
    except Exception:
        pass
