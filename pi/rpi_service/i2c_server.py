#!/usr/bin/env python3
"""Simple HTTP -> I2C bridge for IO Expander

Usage:
  sudo python3 pi/rpi_service/i2c_server.py

POST /api/v1/di/apply
  JSON body: { "di_byte": <0-255>, "config_output": true|false (optional, default true) }

This server will (by default) set the config register to output and write the
provided byte to the output register of the IO Expander at ADDR.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

from flask import Flask, jsonify, request

try:
    from smbus2 import SMBus
except Exception:  # pragma: no cover - runtime dependency
    SMBus = None

LOG = logging.getLogger("i2c_server")
app = Flask(__name__)

# I2C constants (match docs)
BUS = 1
ADDR = 0x20
REG_OUTPUT = 0x02
REG_CONFIG = 0x06


def _write_i2c(di_byte: int, config_output: bool = True) -> None:
    if SMBus is None:
        raise RuntimeError("smbus2 not installed")
    with SMBus(BUS) as bus:
        if config_output:
            # 0 = output for all bits
            bus.write_byte_data(ADDR, REG_CONFIG, 0x00)
        # Ensure value is a single byte
        val = int(di_byte) & 0xFF
        bus.write_byte_data(ADDR, REG_OUTPUT, val)


@app.route("/api/v1/di/apply", methods=["POST"])
def apply_di():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "missing json body"}), 400

    di = data.get("di_byte")
    if di is None:
        return jsonify({"error": "di_byte required"}), 400
    try:
        di_int = int(di)
    except Exception:
        return jsonify({"error": "di_byte must be integer"}), 400
    if not (0 <= di_int <= 0xFF):
        return jsonify({"error": "di_byte out of range 0-255"}), 400

    config_output = data.get("config_output", True)

    try:
        _write_i2c(di_int, config_output=config_output)
    except Exception as e:
        LOG.exception("I2C write failed")
        return jsonify({"error": "i2c write failed", "detail": str(e)}), 500

    return jsonify({"ok": True, "written": di_int}), 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True}), 200


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    host = os.getenv("I2C_SERVER_HOST", "0.0.0.0")
    port = int(os.getenv("I2C_SERVER_PORT", "8000"))
    LOG.info("Starting i2c_server on %s:%s", host, port)
    app.run(host=host, port=port)


if __name__ == "__main__":
    main()
