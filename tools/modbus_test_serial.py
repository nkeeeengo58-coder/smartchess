"""
Simple Modbus RTU test script.
Usage (PowerShell):
  . .venv\Scripts\Activate.ps1
  python tools\modbus_test_serial.py --port COM5 --baud 19200 --unit 15 --address 32

This script sends a single Read Holding Registers (0x03) request for 1 register
and prints the raw hex response and parsed 16-bit value(s).
"""
import serial
import time
import argparse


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
    msg = bytes([unit & 0xFF, 0x03, (address >> 8) & 0xFF, address & 0xFF, (quantity >> 8) & 0xFF, quantity & 0xFF])
    c = crc16(msg)
    msg += bytes([c & 0xFF, (c >> 8) & 0xFF])
    return msg


def parse_response(resp: bytes):
    # expect: addr(1) func(1) byte_count(1) data(2*n) crc(2)
    if len(resp) < 5:
        raise ValueError('short response')
    body = resp[:-2]
    crc_recv = resp[-2] | (resp[-1] << 8)
    crc_calc = crc16(body)
    if crc_recv != crc_calc:
        raise ValueError('CRC mismatch')
    func = body[1]
    if func & 0x80:
        raise ValueError(f'Modbus exception code {body[2]}')
    byte_count = body[2]
    data_bytes = body[3:3+byte_count]
    vals = []
    for i in range(0, len(data_bytes), 2):
        hi = data_bytes[i]
        lo = data_bytes[i+1] if i+1 < len(data_bytes) else 0
        vals.append((hi << 8) | lo)
    return vals


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--port', required=True, help='COM port, e.g. COM5')
    p.add_argument('--baud', type=int, default=19200)
    p.add_argument('--unit', type=int, default=15)
    p.add_argument('--address', type=int, default=32)
    p.add_argument('--timeout', type=float, default=1.0)
    args = p.parse_args()

    print(f"Opening {args.port} @ {args.baud}, unit={args.unit}, addr={args.address}")
    try:
        ser = serial.Serial(port=args.port, baudrate=args.baud, timeout=0.1)
    except Exception as e:
        print('Failed to open serial:', e)
        raise

    req = build_read(args.unit, args.address, 1)
    print('Request:', req.hex())
    ser.reset_input_buffer()
    ser.write(req)
    # wait briefly then read
    resp = b''
    deadline = time.time() + args.timeout
    while time.time() < deadline:
        chunk = ser.read(256)
        if chunk:
            resp += chunk
        else:
            time.sleep(0.01)
    ser.close()

    if not resp:
        print('No response (timeout)')
    else:
        print('Raw response:', resp.hex())
        try:
            vals = parse_response(resp)
            print('Parsed values:', vals)
        except Exception as e:
            print('Failed to parse response:', e)
