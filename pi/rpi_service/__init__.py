"""RPi service package for SmartChecker (skeleton)

This package contains a minimal Raspberry Pi agent that receives ControlCommand
from Host, validates, and forwards to an inverter adapter. It also exposes
capture and DI endpoints as placeholders.

This is a skeleton: concrete hardware integration should be implemented in
`inverter_adapter.py`, `capture.py`, and `di_bank.py`.
"""

__version__ = "0.1"
