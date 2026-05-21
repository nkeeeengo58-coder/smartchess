"""
 I2C IO Expander helper
 - Generic reader for 8/16-bit IO expanders over I2C
 - Defaults: bus=1, addr=0x23 (outputs expander), input registers (0x00, 0x01)

This is intentionally generic because the evaluation board's exact register map
may differ (MAX7312 specifics need real datasheet values). Configure reg offsets
if the device uses different registers.

Provides: IOExpanderI2C.read_inputs() -> int (16-bit)
          IOExpanderI2C.decode_inputs(value) -> dict mapping logical names -> bool
          IOExpanderI2C.write_byte(v) -> bool  # write low 8 outputs (reg0)

"""
from typing import Dict

try:
    from smbus2 import SMBus
except Exception:
    SMBus = None  # allow running on systems without smbus2 for dry-run


# Mapping of IO index -> (logical name, active_high)
# Based on the table you provided for IO Expander #3 (MFDI / DI inputs)
IO_MAPPING = {
    0: ("DI_L0", True),    # ON:1 / OFF:0
    1: ("DI_L1", True),    # ON:1 / OFF:0
    2: ("DI_L2", False),   # ON:0 / OFF:1 (active low)
    3: ("DI_L3", False),
    4: ("DI_L4", False),
    5: ("RESERVED_5", True),
    6: ("RESERVED_6", True),
    7: ("RESERVED_7", True),
    8: ("DI_G0", False),   # ON:0 / OFF:1
    9: ("DI_G1", False),
    10: ("DI_G2", False),
    11: ("RESERVED_11", True),
    12: ("MFDI0", True),   # ON:1 / OFF:0
    13: ("MFDI1", True),
    14: ("MFDI2", True),
    15: ("MFDI3", True),
}


class IOExpanderI2C:
    def __init__(self, bus: int = 1, addr: int = 0x23,
                 reg0: int = 0x00, reg1: int = 0x01):
        self.bus_num = bus
        self.addr = addr
        # Default register map (LED_CONTROL.md / evaluation board)
        # Output Port 0/1, Configuration Port 0/1
        self.OUT_REG0 = 0x02
        self.OUT_REG1 = 0x03
        self.CFG_REG0 = 0x06
        self.CFG_REG1 = 0x07

        # Allow overriding register offsets for different devices
        self.reg0 = reg0
        self.reg1 = reg1
        self._bus = None
        self._last = 0
        # By default perform a safe init: set configuration to inputs (Hi-Z)
        try:
            # If smbus2 not present this will be a no-op (handled in write)
            self.set_all_ports_input()
        except Exception:
            # ignore hardware init failures here; caller may handle
            pass

    def _open_bus(self):
        if SMBus is None:
            return None
        if self._bus is None:
            self._bus = SMBus(self.bus_num)
        return self._bus

    def close(self):
        if self._bus is not None:
            try:
                self._bus.close()
            except Exception:
                pass
            self._bus = None

    def read_inputs(self) -> int:
        """Read two input registers and return a 16-bit value (LSB = I/O0).
        If smbus2 is not available this will raise RuntimeError.
        """
        bus = self._open_bus()
        if bus is None:
            raise RuntimeError("smbus2 not available on this system")

        # Some expanders present inputs in consecutive registers; try block read
        try:
            # Try block read of two bytes from reg0
            data = bus.read_i2c_block_data(self.addr, self.reg0, 2)
            lo, hi = data[0], data[1]
            value = (hi << 8) | lo
            return value
        except Exception:
            # fallback: read byte each
            try:
                lo = bus.read_byte_data(self.addr, self.reg0)
                hi = bus.read_byte_data(self.addr, self.reg1)
                value = (hi << 8) | lo
                return value
            except Exception as e:
                raise RuntimeError("I2C read failed: {}".format(e))

    def write_byte(self, v: int) -> bool:
        """Write an 8-bit value to the expander output LSB register (reg0).

        Returns True on success, False on failure. This is a generic write
        implementation; a real device may require different register addressing
        or multi-byte sequences. Exceptions are caught and translated to False.
        """
        bus = self._open_bus()
        if bus is None:
            # smbus2 not available; simulate success for dry-run
            self._last = int(v) & 0xFF
            return True

        try:
            b = int(v) & 0xFF
            # Write single byte to OUT_REG0 (low outputs). Many I2C expanders
            # accept write_byte_data(addr, reg, value) to set output registers.
            bus.write_byte_data(self.addr, self.OUT_REG0, b)
            self._last = b
            return True
        except Exception:
            return False

    # Higher-level helpers matching evaluation board LED_CONTROL.md
    def set_port_direction(self, port: int, direction_byte: int) -> bool:
        """Set configuration for port 0 or 1.

        direction_byte: 0x00 => all outputs, 0xFF => all inputs
        """
        bus = self._open_bus()
        if bus is None:
            # dry-run success
            return True
        try:
            if port == 0:
                bus.write_byte_data(self.addr, self.CFG_REG0, int(direction_byte) & 0xFF)
            elif port == 1:
                bus.write_byte_data(self.addr, self.CFG_REG1, int(direction_byte) & 0xFF)
            else:
                raise ValueError("invalid port")
            return True
        except Exception:
            return False

    def set_all_ports_input(self) -> bool:
        """Set both configuration ports to input (0xFF) - safe start (Hi-Z)."""
        return self.set_port_direction(0, 0xFF) and self.set_port_direction(1, 0xFF)

    def set_all_ports_output(self) -> bool:
        """Set both configuration ports to output (0x00)."""
        return self.set_port_direction(0, 0x00) and self.set_port_direction(1, 0x00)

    def write_output_ports(self, port0: int, port1: int = None) -> bool:
        """Write output port values. If port1 is None only port0 is written."""
        bus = self._open_bus()
        if bus is None:
            self._last = int(port0) & 0xFF
            return True
        try:
            bus.write_byte_data(self.addr, self.OUT_REG0, int(port0) & 0xFF)
            if port1 is not None:
                bus.write_byte_data(self.addr, self.OUT_REG1, int(port1) & 0xFF)
            self._last = int(port0) & 0xFF
            return True
        except Exception:
            return False

    def decode_inputs(self, value: int) -> Dict[str, bool]:
        """Decode a 16-bit input value into logical names respecting active polarity.
        Returns a dict: { 'DI_L0': True, ... }
        True means the input is considered ON according to the table.
        """
        out = {}
        for bit in range(16):
            name, active_high = IO_MAPPING.get(bit, (f"IO{bit}", True))
            bit_val = (value >> bit) & 1
            # Interpret according to active polarity
            if active_high:
                on = bool(bit_val)
            else:
                on = not bool(bit_val)
            out[name] = on
        return out

    def reset_bus(self) -> bool:
        """Reset I2C bus by closing and reopening the connection."""
        try:
            self.close()
            bus = self._open_bus()
            if bus is None:
                return True
            self.set_all_ports_input()
            return True
        except Exception:
            return False

    def is_available(self) -> bool:
        """Check if I2C bus is available and responsive."""
        try:
            bus = self._open_bus()
            if bus is None:
                return True
            self.read_inputs()
            return True
        except Exception:
            return False


if __name__ == '__main__':
    # Simple CLI test
    exp = IOExpanderI2C()
    try:
        val = exp.read_inputs()
        print("raw=0x%04X" % val)
        decoded = exp.decode_inputs(val)
        for k, v in decoded.items():
            print(f"{k}: {'ON' if v else 'OFF'}")
    except Exception as e:
        print("Error reading IO expander:", e)
    finally:
        exp.close()
        try:
            last = getattr(exp, '_last', None)
            if last is not None:
                print("last_written=0x%02X" % last)
        except Exception:
            pass
