#!/usr/bin/env python3
"""RS-485 send/receive helper using libgpiod for DE control.

Usage:
  sudo python3 pi/tools/rs485_de_test_gpiod.py --port /dev/ttyUSB0 --baud 19200 --chip gpiochip0 --line 23 --hex 0F03004D00011533

This asserts the specified GPIO line for DE, sends the raw hex frame, then
releases the line to receive and prints RX (hex).
"""
import argparse
import sys
import time

try:
    import serial
except Exception:
    print('pyserial required: pip install pyserial', file=sys.stderr)
    raise

try:
    import gpiod
except Exception:
    # Allow import to succeed on non-RPi/dev environments; defer fatal error until runtime.
    print('python gpiod binding not available; GPIO operations will fail if used', file=sys.stderr)
    gpiod = None


def hex_to_bytes(h: str) -> bytes:
    h = h.strip().replace('0x', '').replace(' ', '')
    if len(h) % 2:
        h = '0' + h
    return bytes.fromhex(h)


def request_line(chip_name: str, line_offset: int):
    if gpiod is None:
        raise RuntimeError('gpiod binding not available')
    chip = gpiod.Chip(chip_name)
    line = chip.get_line(line_offset)
    # Try common request signatures
    try:
        line.request(consumer='rs485_de_test', type=gpiod.LINE_REQ_DIR_OUT, default_vals=[0])
    except Exception:
        # Fallback to older constant name
        line.request(consumer='rs485_de_test', type=gpiod.LINE_REQUEST_DIRECTION_OUTPUT, default_vals=[0])
    return line


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--port', default='/dev/ttyUSB0')
    p.add_argument('--baud', type=int, default=19200)
    p.add_argument('--chip', default='gpiochip0', help='gpiod chip name')
    p.add_argument('--line', type=int, required=True, help='line offset number on chip (usually BCM number)')
    p.add_argument('--hex', dest='hexstr', required=True, help='frame to send as hex')
    p.add_argument('--timeout', type=float, default=0.2)
    p.add_argument('--delay-after-tx', type=float, default=0.02)
    args = p.parse_args()

    frame = hex_to_bytes(args.hexstr)

    ser = serial.Serial(args.port, baudrate=args.baud, timeout=args.timeout)
    try:
        line = request_line(args.chip, args.line)
    except Exception as e:
        print('Failed to request line:', e, file=sys.stderr)
        ser.close()
        sys.exit(2)

    try:
        # assert DE
        try:
            line.set_value(1)
        except Exception:
            # older API: set_values
            line.set_values([1])
        time.sleep(0.005)
        ser.reset_input_buffer()
        ser.write(frame)
        ser.flush()
        time.sleep(args.delay_after_tx)
        # release DE
        try:
            line.set_value(0)
        except Exception:
            line.set_values([0])
        time.sleep(0.002)
        rx = ser.read(1024) or b''
        print('TX(hex):', frame.hex())
        print('RX(hex):', rx.hex())
    finally:
        try:
            ser.close()
        except Exception:
            pass
        try:
            line.release()
        except Exception:
            pass


if __name__ == '__main__':
    main()
