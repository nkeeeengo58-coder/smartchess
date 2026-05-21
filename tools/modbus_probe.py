#!/usr/bin/env python3
"""
Probe Modbus RTU slaves on a serial port by scanning unit IDs.
Usage:
  python3 tools/modbus_probe.py --port /dev/ttyUSB0 --baud 19200

Sends a single Read Holding Registers (0x03) request for address 0x20 (configurable)
and prints any raw responses and parsed values.
"""
import argparse
import time
import serial


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for a in data:
        crc ^= a
        for _ in range(8):
            if (crc & 0x0001):
                crc >>= 1
                crc ^= 0xA001
            else:
                crc >>= 1
    return crc


def build_read(unit: int, address: int, quantity: int = 1) -> bytes:
    msg = bytes([unit & 0xFF, 0x03, (address >> 8) & 0xFF, address & 0xFF,
                 (quantity >> 8) & 0xFF, quantity & 0xFF])
    c = crc16(msg)
    msg += bytes([c & 0xFF, (c >> 8) & 0xFF])
    return msg


def parse_response(resp: bytes):
    if len(resp) < 5:
        return None
    body = resp[:-2]
    crc_recv = resp[-2] | (resp[-1] << 8)
    crc_calc = crc16(body)
    if crc_recv != crc_calc:
        return None
    func = body[1]
    if func & 0x80:
        return None
    byte_count = body[2]
    data_bytes = body[3:3+byte_count]
    vals = []
    for i in range(0, len(data_bytes), 2):
        hi = data_bytes[i]
        lo = data_bytes[i+1] if i+1 < len(data_bytes) else 0
        vals.append((hi << 8) | lo)
    return vals


def probe(port: str, baud: int, address: int, start: int, end: int, timeout: float):
    print(f"Probing {port} @ {baud}, units {start}-{end}, addr=0x{address:02x}")
    results = []
    for unit in range(start, end+1):
        req = build_read(unit, address, 1)
        try:
            ser = serial.Serial(port=port, baudrate=baud, timeout=0.05)
        except Exception as e:
            print('Failed to open serial:', e)
            return results
        ser.reset_input_buffer()
        ser.write(req)
        resp = b''
        deadline = time.time() + timeout
        while time.time() < deadline:
            chunk = ser.read(256)
            if chunk:
                resp += chunk
            else:
                time.sleep(0.01)
        ser.close()
        if resp:
            vals = parse_response(resp)
            results.append((unit, resp.hex(), vals))
            print(f"Unit {unit}: raw={resp.hex()} parsed={vals}")
        else:
            # print minimal progress
            print('.', end='', flush=True)
    print('\nDone')
    return results


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--port', required=True)
    p.add_argument('--baud', type=int, default=19200)
    p.add_argument('--address', type=lambda x: int(x, 0), default=0x20)
    p.add_argument('--start', type=int, default=1)
    p.add_argument('--end', type=int, default=247)
    p.add_argument('--timeout', type=float, default=0.2)
    args = p.parse_args()
    probe(args.port, args.baud, args.address, args.start, args.end, args.timeout)
