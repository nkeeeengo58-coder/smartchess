#!/usr/bin/env python3
"""
Test runner for the I2C IO expander (MFDI)
Usage:
  sudo python3 pi/rpi_service/test_mfdi.py

This script reads the IO expander inputs and prints decoded logical names and states.
It expects smbus2 to be installed on the Raspberry Pi.
"""

import time
from smbus2 import SMBus

BUS = 1
ADDR = 0x20
REG_OUTPUT = 0x02
REG_CONFIG = 0x06
 
def main():
    with SMBus(BUS) as bus:
        # 安全: まず input モード（全消灯）
        bus.write_byte_data(ADDR, REG_CONFIG, 0xFF)
        time.sleep(0.1)
        # 出力モードに
        bus.write_byte_data(ADDR, REG_CONFIG, 0x00)
        for _ in range(5):
            # 点灯（Active-Low -> 0）
            bus.write_byte_data(ADDR, REG_OUTPUT, 0x00)
            print("ON")
            time.sleep(0.5)
            # 消灯（High -> 1）
            bus.write_byte_data(ADDR, REG_OUTPUT, 0xFF)
            print("OFF")
            time.sleep(0.5)
        # 終了時は安全に全消灯（入力モード）
        bus.write_byte_data(ADDR, REG_OUTPUT, 0xFF)
        bus.write_byte_data(ADDR, REG_CONFIG, 0xFF)
        print("Done")


if __name__ == "__main__":
    main()
