"""Simple runner to exercise Ethernet (optional) and I2C IO expander outputs.

- initialize an I2C IOExpander (via `ioexpander_i2c.IOExpanderI2C`)
- write a visible pattern to the outputs (useful for LED/indicator verification)
- optionally POST the same `di_byte` to a configured HTTP endpoint (Ethernet send)

This script is intended to be built with PyInstaller on the Raspberry Pi to
produce a single-file executable that operators can double-click / run to
perform a visual verification of outputs and network messaging.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from typing import Iterable, List, Optional

import requests

from .ioexpander_i2c import IOExpanderI2C

LOG = logging.getLogger("rpi.runner")


def pattern_sequence() -> List[int]:
    # Simple walking single-bit pattern for visual confirmation
    return [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x00]


def announce_target(target: str, di_byte: int, timeout_s: float = 2.0) -> bool:
    try:
        payload = {"di_byte": di_byte}
        LOG.debug("Posting to %s payload=%s", target, payload)
        r = requests.post(target, json=payload, timeout=timeout_s)
        LOG.info("POST %s -> %s", target, r.status_code)
        return 200 <= r.status_code < 300
    except Exception:
        LOG.exception("Failed to POST to target %s", target)
        return False


def run_cycle(io_expander, targets: Iterable[str], delay: float, cycles: int):
    seq = pattern_sequence()
    for c in range(cycles):
        LOG.info("Cycle %d/%d", c + 1, cycles)
        for b in seq:
            ok = io_expander.write_byte(b)
            LOG.info("Wrote 0x%02x to IO expander -> ok=%s", b, ok)
            for t in targets:
                if t:
                    announce_target(t, b)
            time.sleep(delay)


def parse_args(argv: Optional[List[str]] = None):
    p = argparse.ArgumentParser(description="Smartchecker RPi runner - toggles IO expander and optionally POSTs di_byte over HTTP")
    p.add_argument("--bus", type=int, default=1, help="I2C bus number (default: 1)")
    p.add_argument("--addr", type=lambda x: int(x, 0), default=0x20, help="I2C device address (hex or dec), default: 0x20")
    p.add_argument("--target", type=str, default="", help="Optional HTTP target URL to POST di_byte, e.g. http://192.168.1.100:8000/api/v1/di/apply")
    p.add_argument("--delay", type=float, default=0.5, help="Delay between steps in seconds")
    p.add_argument("--cycles", type=int, default=3, help="Number of cycles to run the pattern")
    p.add_argument("--verbose", action="store_true")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None):
    args = parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    LOG.info("Starting runner (i2c bus=%s addr=0x%02x)", args.bus, args.addr)
    io_expander = IOExpanderI2C(bus=args.bus, addr=args.addr)

    # Per LED_CONTROL.md: ensure ports are configured as outputs before driving LEDs
    try:
        if hasattr(io_expander, 'set_all_ports_output'):
            ok = io_expander.set_all_ports_output()
            LOG.info("Configured expander ports to output -> %s", ok)
    except Exception:
        LOG.exception("Failed to configure expander ports as output")

    targets = [args.target] if args.target else []

    try:
        run_cycle(io_expander, targets, delay=args.delay, cycles=args.cycles)
        LOG.info("Completed %d cycles", args.cycles)
    except KeyboardInterrupt:
        LOG.info("Interrupted by user")
        sys.exit(1)


if __name__ == "__main__":
    main()
