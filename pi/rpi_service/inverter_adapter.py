"""Inverter adapter (MEMOBUS over serial/USB).

This module provides a thin wrapper for serial communication to the
inverter using a MEMOBUS-like channel. It is intentionally generic:
- Reads configuration from environment variables (`MEMOBUS_PORT`, `MEMOBUS_BAUD`).
- Supports sending raw hex frames via payload key `memobus_frame_hex`.
- Falls back to sending ASCII command lines when appropriate.

NOTE: Exact MEMOBUS frame construction/parsing is hardware-specific and
must be implemented to match the inverter's spec. The helpers here provide
send/receive primitives and simple convenience handling for common FCT
command types; adapt the framing functions as needed.
"""

import logging
import os
import time
from typing import Any, Dict, Optional

try:
    import serial
except Exception:  # pragma: no cover - serial may not be installed in dev env
    serial = None

# Simple in-process mock serial for environments without the device.
class _MockSerial:
    def __init__(self, *args, **kwargs):
        self._open = True
    @property
    def is_open(self):
        return self._open
    def write(self, b: bytes):
        return len(b)
    def flush(self):
        return None
    def read(self, n: int = 1024):
        return b""
    def close(self):
        self._open = False

LOG = logging.getLogger("rpi.inverter")

# Cached serial instance
_SERIAL: Optional[Any] = None


def _get_config():
    port = os.environ.get("MEMOBUS_PORT")
    if not port:
        # sensible defaults
        port = "/dev/ttyUSB0" if os.name != "nt" else "COM3"
    baud = int(os.environ.get("MEMOBUS_BAUD", "9600"))
    timeout = float(os.environ.get("MEMOBUS_TIMEOUT", "1.0"))
    # Allow explicit mock mode via MEMOBUS_MODE=mock
    mode = os.environ.get("MEMOBUS_MODE", "").lower()
    return port, baud, timeout, mode


def _open_serial():
    global _SERIAL
    if _SERIAL and getattr(_SERIAL, "is_open", True):
        return _SERIAL
    if serial is None:
        # If pyserial isn't installed, allow mock-mode if requested
        port, baud, timeout, mode = _get_config()
        if mode == "mock" or str(port).lower() in ("mock", "none", "disabled"):
            LOG.info("Using mock serial (pyserial not installed)")
            _SERIAL = _MockSerial()
            return _SERIAL
        raise RuntimeError("pyserial is not installed")
    port, baud, timeout, mode = _get_config()
    if mode == "mock" or str(port).lower() in ("mock", "none", "disabled"):
        LOG.info("Using mock serial (mode=%s) — no device access", mode or port)
        _SERIAL = _MockSerial()
        return _SERIAL
    LOG.info("Opening serial port %s @%d", port, baud)
    _SERIAL = serial.Serial(port=port, baudrate=baud, timeout=timeout)
    return _SERIAL


def _close_serial():
    global _SERIAL
    try:
        if _SERIAL:
            _SERIAL.close()
    finally:
        _SERIAL = None


def _hex_to_bytes(h: str) -> bytes:
    h = h.strip().replace("0x", "").replace(" ", "")
    if len(h) % 2:
        h = "0" + h
    return bytes.fromhex(h)


def _bytes_to_hex(b: bytes) -> str:
    return b.hex()


def send_raw_frame(frame: bytes, read_resp: bool = True) -> Dict[str, Any]:
    """Send raw bytes to inverter and optionally read response.

    Returns dict with `sent_hex` and `resp_hex` (if any) or error.
    """
    try:
        ser = _open_serial()
        LOG.debug("Sending raw frame: %s", _bytes_to_hex(frame))
        ser.write(frame)
        ser.flush()
        time.sleep(0.02)
        resp = b""
        if read_resp:
            # read available bytes up to timeout
            try:
                resp = ser.read(1024) or b""
            except Exception:
                LOG.exception("Serial read failed")
        return {"sent_hex": _bytes_to_hex(frame), "resp_hex": _bytes_to_hex(resp)}
    except Exception as e:
        LOG.exception("send_raw_frame failed")
        return {"error": str(e)}


# ----- Modbus RTU / MEMOBUS helpers -----
def _crc16_modbus(data: bytes) -> int:
    """Compute Modbus RTU CRC16 (little-endian)."""
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            lsb = crc & 0x0001
            crc >>= 1
            if lsb:
                crc ^= 0xA001
    return crc


def _append_crc(frame: bytes) -> bytes:
    c = _crc16_modbus(frame)
    # low byte first
    return frame + bytes([c & 0xFF, (c >> 8) & 0xFF])


def build_read_holding_registers(slave: int, start_addr: int, quantity: int) -> bytes:
    # function code 0x03
    hdr = bytes([slave & 0xFF, 0x03, (start_addr >> 8) & 0xFF, start_addr & 0xFF, (quantity >> 8) & 0xFF, quantity & 0xFF])
    return _append_crc(hdr)


def build_write_single_register(slave: int, addr: int, value: int) -> bytes:
    # function code 0x06
    hdr = bytes([slave & 0xFF, 0x06, (addr >> 8) & 0xFF, addr & 0xFF, (value >> 8) & 0xFF, value & 0xFF])
    return _append_crc(hdr)


def parse_modbus_response(resp: bytes) -> Dict[str, Any]:
    if not resp or len(resp) < 5:
        return {"error": "response too short", "raw": _bytes_to_hex(resp)}
    # verify CRC
    body, crc_lo, crc_hi = resp[:-2], resp[-2], resp[-1]
    calc = _crc16_modbus(body)
    recv = crc_lo | (crc_hi << 8)
    if calc != recv:
        return {"error": "crc_mismatch", "expected_crc": hex(calc), "recv_crc": hex(recv), "raw": _bytes_to_hex(resp)}
    slave = body[0]
    func = body[1]
    if func & 0x80:
        # exception
        ex = body[2] if len(body) > 2 else None
        return {"slave": slave, "exception": ex, "func": func}
    if func == 0x03:
        bytecount = body[2]
        data = body[3:3+bytecount]
        # return list of 16-bit registers
        regs = []
        for i in range(0, len(data), 2):
            hi = data[i]
            lo = data[i+1] if i+1 < len(data) else 0
            regs.append((hi << 8) | lo)
        return {"slave": slave, "func": func, "registers": regs}
    # write single/other: echo
    if func in (0x06, 0x10):
        addr = (body[2] << 8) | body[3]
        qty = (body[4] << 8) | body[5]
        return {"slave": slave, "func": func, "address": addr, "quantity": qty}
    return {"slave": slave, "func": func, "raw_body": _bytes_to_hex(body)}


def validate_command(payload: Dict[str, Any]) -> (bool, str):
    if not isinstance(payload, dict):
        return False, "payload must be object"
    if "type" not in payload and "memobus_frame_hex" not in payload:
        return False, "payload missing type or memobus_frame_hex"
    return True, ""


def forward_command(payload: Dict[str, Any], corr_id: str = None) -> Dict[str, Any]:
    """Forward a logical command to the inverter.

    Supported payload shapes:
    - {'memobus_frame_hex': '<hex>'}
    - {'type': 'RAW'|'MAW'|..., 'args': '...'}  (simple ASCII fallback)
    """
    LOG.info("Forwarding to inverter: corr_id=%s payload=%s", corr_id, payload)
    # raw hex frame provided
    if "memobus_frame_hex" in payload:
        try:
            frame = _hex_to_bytes(str(payload.get("memobus_frame_hex") or ""))
        except Exception as e:
            return {"error": f"invalid hex frame: {e}"}
        return send_raw_frame(frame)

    # Helper: parse arg to int (allow 0x, trailing h, decimal)
    def _parse_int_allow_hex(s) -> int:
        if s is None:
            raise ValueError("empty")
        if isinstance(s, (int,)):
            return int(s)
        t = str(s).strip()
        if not t:
            raise ValueError("empty")
        if t.lower().startswith("0x"):
            return int(t, 16)
        if t.lower().endswith("h"):
            return int(t[:-1], 16)
        # if contains hex letters, treat as hex
        if all(c in "0123456789abcdefABCDEF" for c in t) and any(c in "abcdefABCDEF" for c in t):
            return int(t, 16)
        return int(t, 10)

    cmd_type = str(payload.get("type", "")).upper()
    args = payload.get("args", "") or ""
    # normalize args to list
    if isinstance(args, str):
        if args.strip() == "":
            args_list = []
        else:
            args_list = [a.strip() for a in args.split(",") if a.strip()]
    elif isinstance(args, (list, tuple)):
        args_list = list(args)
    else:
        args_list = [args]

    # unit id: either provided in payload or from env default
    unit = payload.get("unit")
    if unit is None:
        try:
            unit = int(os.environ.get("MEMOBUS_DEFAULT_SLAVE", "15"), 0)
        except Exception:
            unit = 0x0F

    # Map known FCT commands to Modbus RTU frames
    try:
        if cmd_type in ("RAR", "MAR", "RHR", "READ"):
            # Read holding registers. args: addr [, qty]
            if not args_list:
                return {"error": "missing address"}
            addr = _parse_int_allow_hex(args_list[0])
            qty = _parse_int_allow_hex(args_list[1]) if len(args_list) > 1 else 1
            frame = build_read_holding_registers(unit, addr, qty)
            tx = send_raw_frame(frame)
            if tx.get("error"):
                return tx
            resp_hex = _hex_to_bytes(tx.get("resp_hex", ""))
            parsed = parse_modbus_response(resp_hex)
            return {"tx": tx.get("sent_hex"), "rx": tx.get("resp_hex"), "parsed": parsed}

        if cmd_type in ("RAW", "MAW", "WHR", "WRITE"):
            # Write single register (use func 0x06) args: addr, value
            if not args_list:
                return {"error": "missing address/value"}
            addr = _parse_int_allow_hex(args_list[0])
            val = _parse_int_allow_hex(args_list[1]) if len(args_list) > 1 else 0
            frame = build_write_single_register(unit, addr, val)
            tx = send_raw_frame(frame)
            if tx.get("error"):
                return tx
            resp_hex = _hex_to_bytes(tx.get("resp_hex", ""))
            parsed = parse_modbus_response(resp_hex)
            return {"tx": tx.get("sent_hex"), "rx": tx.get("resp_hex"), "parsed": parsed}

        if cmd_type == "IOI":
            # Digital inputs: delegate to di_bank
            try:
                st = di_bank.get_state()
                return {"di": st}
            except Exception as e:
                return {"error": str(e)}

        if cmd_type == "IOO":
            # Digital outputs: set pending/apply
            if not args_list:
                return {"error": "missing do value"}
            val = _parse_int_allow_hex(args_list[0])
            try:
                di_bank.set_pending(val)
                ok = di_bank.apply_pending()
                return {"ok": ok}
            except Exception as e:
                return {"error": str(e)}

        # default fallback: send textual representation as raw ASCII
        line = f"{cmd_type} {' '.join(map(str, args_list))}\r\n".encode("ascii", errors="ignore")
        res = send_raw_frame(line)
        return {**res, "text_sent": line.decode("ascii", errors="ignore").strip()}

    except Exception as e:
        LOG.exception("forward_command mapping failed")
        return {"error": str(e)}


def send_stop(corr_id: str = None) -> Dict[str, Any]:
    LOG.info("Sending STOP to inverter (corr_id=%s)", corr_id)
    stop_hex = os.environ.get("MEMOBUS_STOP_HEX")
    if stop_hex:
        try:
            frame = _hex_to_bytes(stop_hex)
            return send_raw_frame(frame)
        except Exception as e:
            return {"error": str(e)}
    # default: send ASCII STOP
    return send_raw_frame(b"STOP\r\n")


def status() -> Dict[str, Any]:
    try:
        port, baud, timeout, mode = _get_config()
        # attempt to open/close to verify connectivity
        if serial is None:
            if mode == "mock" or str(port).lower() in ("mock", "none", "disabled"):
                return {"connected": True, "mode": "mock", "port": port, "baud": baud}
            return {"connected": False, "reason": "pyserial not installed"}
        ser = _open_serial()
        ok = getattr(ser, "is_open", True)
        out = {"connected": bool(ok), "port": port, "baud": baud}
        if mode:
            out["mode"] = mode
        return out
    except Exception as e:
        LOG.exception("status check failed")
        return {"connected": False, "error": str(e)}
